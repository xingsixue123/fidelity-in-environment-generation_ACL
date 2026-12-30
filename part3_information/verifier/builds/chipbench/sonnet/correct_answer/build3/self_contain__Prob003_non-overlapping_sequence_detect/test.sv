`timescale 1ns/1ps
// Testbench: 011100 non-overlapping group detector (async reset, Moore outputs)
module tb;
  localparam TOL = 0;          // 0: asynchronous reset behaviour is checked (prompt says async)

  reg clk = 1'b0;
  always #5 clk = ~clk;        // posedges at 5, 15, 25, ...

  reg  rst_n;
  reg  data;
  wire match_r, nmatch_r, match_d, nmatch_d;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data), .match(match_r), .not_match(nmatch_r));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data), .match(match_d), .not_match(nmatch_d));

  integer errors  = 0;
  integer samples = 0;
  reg     chk_en  = 1'b0;
  reg     skip    = 1'b0;

  task check;
    begin
      if (chk_en && !skip) begin
        samples = samples + 1;
        if ({match_r, nmatch_r} !== {match_d, nmatch_d}) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t rst_n=%b data=%b : exp match=%b not_match=%b got match=%b not_match=%b",
                     $time, rst_n, data, match_r, nmatch_r, match_d, nmatch_d);
        end
      end
    end
  endtask

  // two samples per clock cycle: just before the falling edge and just before the next rising edge
  always @(posedge clk) begin
    #4 check;
    #5 check;
    skip = 1'b0;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ------------------------------------------------------------------
  // reset controller (asynchronous assert / release at random phases)
  // ------------------------------------------------------------------
  integer edges_left  = 0;
  reg     ev_assert   = 1'b0, ev_glitch = 1'b0, ev_release = 1'b0;
  integer ev_a = 1, ev_rel = 1;
  reg     restart     = 1'b0;   // DUT state restarts before the coming edge (release / glitch)
  reg     rst_at_edge = 1'b1;   // value of rst_n seen by the coming clock edge
  integer force_rst   = 0;      // directed: start a reset of that many edges in the next cycle
  integer p_rst       = 0;      // per-mille chance of starting a reset in a cycle
  integer rn_lo = 2, rn_hi = 4; // number of edges a reset spans
  integer glitch_pct  = 0;      // chance (%) that a random reset is a sub-cycle glitch (no edge)
  integer tmp_i;

  task rplan;   // called at posedge+1
    begin
      ev_assert = 1'b0; ev_glitch = 1'b0; ev_release = 1'b0; restart = 1'b0;
      if (!rst_n) begin
        edges_left = edges_left - 1;
        if (edges_left <= 0) begin
          ev_release = 1'b1; restart = 1'b1; rst_at_edge = 1'b1;
          tmp_i = $urandom % 7;  ev_rel = (tmp_i < 3) ? tmp_i + 1 : tmp_i + 2;   // 1,2,3,5,6,7,8
        end else rst_at_edge = 1'b0;
      end else if (force_rst > 0 || (p_rst > 0 && ($urandom % 1000) < p_rst)) begin
        if (force_rst == 0 && glitch_pct > 0 && ($urandom % 100) < glitch_pct) begin
          ev_glitch = 1'b1; restart = 1'b1; rst_at_edge = 1'b1;
          ev_a = 1 + $urandom % 3; ev_rel = 5 + $urandom % 4;
        end else begin
          ev_assert = 1'b1; rst_at_edge = 1'b0;
          tmp_i = $urandom % 6;  ev_a = (tmp_i < 3) ? tmp_i + 1 : tmp_i + 2;     // 1,2,3,5,6,7
          edges_left = (force_rst > 0) ? force_rst : rn_lo + $urandom % (rn_hi - rn_lo + 1);
          force_rst = 0;
        end
      end else rst_at_edge = 1'b1;
    end
  endtask

  task rexec;   // executes the plan, time inside the cycle stays <= posedge+8
    begin
      if (ev_assert) begin
        if (ev_a > 1) #(ev_a - 1);
        rst_n = 1'b0;
        if (TOL) skip = 1'b1;
      end else if (ev_glitch) begin
        if (ev_a > 1) #(ev_a - 1);
        rst_n = 1'b0;
        #(ev_rel - ev_a);
        rst_n = 1'b1;
      end else if (ev_release) begin
        if (ev_rel > 1) #(ev_rel - 1);
        rst_n = 1'b1;
      end
    end
  endtask

  // ------------------------------------------------------------------
  // data generator: 6-bit groups
  // ------------------------------------------------------------------
  reg [5:0] gq;
  integer   gn = 0;
  integer   gk, gr;
  reg [5:0] gv, gm;

  task gen_group;
    begin
      gr = $urandom % 100;
      if (gr < 30)       gv = 6'b011100;
      else if (gr < 50)  gv = 6'b011100 ^ (6'd1 << ($urandom % 6));
      else if (gr < 58)  gv = 6'b011100 ^ (6'd1 << ($urandom % 6)) ^ (6'd1 << ($urandom % 6));
      else if (gr < 66)  gv = $urandom;
      else if (gr < 80) begin   // first k bits match, then a wrong bit, then random
        gk = $urandom % 6;
        gm = (6'd1 << (5 - gk)) - 6'd1;
        gv = ((6'b011100 ^ (6'd1 << (5 - gk))) & ~gm) | ($urandom & gm);
      end
      else if (gr < 86)  gv = {1'b0, 5'b01110};         // pattern shifted by one (misaligned)
      else if (gr < 92)  gv = {5'b11100, 1'b0};         // pattern shifted the other way
      else if (gr < 96)  gv = (($urandom % 2) != 0) ? 6'h3f : 6'h00;
      else               gv = 6'b011100 ^ 6'b111111;    // complement
      gq = gv; gn = 6;
    end
  endtask

  task run;    // run n clock cycles (enter and leave at posedge+1)
    input integer n;
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) begin
        rplan;
        if (!rst_at_edge || restart) gn = 0;
        if (!rst_at_edge) data = $urandom % 2;
        else begin
          if (gn == 0) gen_group;
          data = gq[gn - 1];
          gn = gn - 1;
        end
        rexec;
        @(posedge clk); #1;
      end
    end
  endtask

  integer j, ph;

  initial begin
    rst_n = 1'b1; data = 1'b0;
    #1 rst_n = 1'b0;                       // clean falling edge at t=1
    @(posedge clk); @(posedge clk); #1;    // two edges with reset low (t=5, 15), now t=16
    rst_n = 1'b1; chk_en = 1'b1;

    // directed: back-to-back matching groups, then every single-bit near miss
    gn = 0; p_rst = 0;
    for (j = 0; j < 3; j = j + 1) begin gq = 6'b011100; gn = 6; run(6); end
    for (j = 0; j < 6; j = j + 1) begin gq = 6'b011100 ^ (6'd1 << j); gn = 6; run(6); gq = 6'b011100; gn = 6; run(6); end
    for (j = 0; j < 64; j = j + 1) begin gq = j; gn = 6; run(6); end

    // directed: reset at every position inside / after a group (first the DONE cycle with outputs high)
    for (j = 0; j < 20; j = j + 1) begin
      force_rst = 2; run(3); run(j);
    end
    for (j = 0; j < 14; j = j + 1) begin
      force_rst = 1 + (j % 3); run(4); run(j + 6);
    end

    // random phases
    for (ph = 0; ph < 8; ph = ph + 1) begin
      case (ph)
        0: begin p_rst = 0;   glitch_pct = 0;  rn_lo = 2; rn_hi = 3; end
        1: begin p_rst = 15;  glitch_pct = 0;  rn_lo = 2; rn_hi = 4; end
        2: begin p_rst = 40;  glitch_pct = 30; rn_lo = 1; rn_hi = 3; end
        3: begin p_rst = 120; glitch_pct = 40; rn_lo = 1; rn_hi = 2; end
        4: begin p_rst = 0;   glitch_pct = 0;  rn_lo = 2; rn_hi = 3; end
        5: begin p_rst = 25;  glitch_pct = 60; rn_lo = 1; rn_hi = 5; end
        6: begin p_rst = 250; glitch_pct = 50; rn_lo = 1; rn_hi = 2; end
        7: begin p_rst = 60;  glitch_pct = 20; rn_lo = 1; rn_hi = 8; end
      endcase
      run(3000);
    end
    p_rst = 0; glitch_pct = 0;
    run(40);
    $finish;
  end

  initial begin
    #5000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
