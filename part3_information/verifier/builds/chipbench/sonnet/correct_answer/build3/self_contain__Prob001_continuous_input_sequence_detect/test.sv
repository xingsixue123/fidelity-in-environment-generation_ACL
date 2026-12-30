`timescale 1ns/1ps
// Testbench: continuous 8-bit sequence detector 0111_0001 (registered match, 1 cycle behind the shift register)
module tb;
  // The prompt does not state whether rst_n acts asynchronously, so a synchronous design is tolerated:
  // the cycle in which reset is asserted is not compared, and resets always span >= 2 clock edges.
  localparam TOL = 1;

  reg clk = 1'b0;
  always #5 clk = ~clk;        // posedges at 5, 15, 25, ...

  reg  rst_n;
  reg  a;
  wire match_r, match_d;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .match(match_r));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .match(match_d));

  integer errors  = 0;
  integer samples = 0;
  reg     chk_en  = 1'b0;
  reg     skip    = 1'b0;

  task check;
    begin
      if (chk_en && !skip) begin
        samples = samples + 1;
        if (match_r !== match_d) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t rst_n=%b a=%b : exp match=%b got match=%b", $time, rst_n, a, match_r, match_d);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check;
    #5 check;
    skip = 1'b0;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ------------------------------------------------------------------
  // reset controller
  // ------------------------------------------------------------------
  integer edges_left  = 0;
  reg     ev_assert   = 1'b0, ev_glitch = 1'b0, ev_release = 1'b0;
  integer ev_a = 1, ev_rel = 1;
  reg     restart     = 1'b0;
  reg     rst_at_edge = 1'b1;
  integer force_rst   = 0;
  integer p_rst       = 0;
  integer rn_lo = 2, rn_hi = 4;
  integer glitch_pct  = 0;
  integer tmp_i;

  task rplan;   // called at posedge+1
    begin
      ev_assert = 1'b0; ev_glitch = 1'b0; ev_release = 1'b0; restart = 1'b0;
      if (!rst_n) begin
        edges_left = edges_left - 1;
        if (edges_left <= 0) begin
          ev_release = 1'b1; restart = 1'b1; rst_at_edge = 1'b1;
          tmp_i = $urandom % 7;  ev_rel = (tmp_i < 3) ? tmp_i + 1 : tmp_i + 2;
        end else rst_at_edge = 1'b0;
      end else if (force_rst > 0 || (p_rst > 0 && ($urandom % 1000) < p_rst)) begin
        if (force_rst == 0 && glitch_pct > 0 && ($urandom % 100) < glitch_pct) begin
          ev_glitch = 1'b1; restart = 1'b1; rst_at_edge = 1'b1;
          ev_a = 1 + $urandom % 3; ev_rel = 5 + $urandom % 4;
        end else begin
          ev_assert = 1'b1; rst_at_edge = 1'b0;
          tmp_i = $urandom % 6;  ev_a = (tmp_i < 3) ? tmp_i + 1 : tmp_i + 2;
          edges_left = (force_rst > 0) ? force_rst : rn_lo + $urandom % (rn_hi - rn_lo + 1);
          force_rst = 0;
        end
      end else rst_at_edge = 1'b1;
    end
  endtask

  task rexec;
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
  // bit stream generator: queue of bits, consumed from q[qn-1]
  // ------------------------------------------------------------------
  localparam [7:0] P = 8'b0111_0001;
  reg [255:0] q;
  integer     qn = 0;
  integer     fill = 1;        // 0: idle zeros, 1: token mix, 2: iid bits (density dens)
  integer     dens = 500;      // per-mille probability of a 1 for fill==2 / random parts
  integer     inj_pct = 50;    // chance of injecting "1110001" after a reset (leading 0 comes from the cleared register)
  integer     gr, gk, gl, gi;
  reg [31:0]  gv;

  task push;
    input [31:0] v;
    input integer len;
    begin
      q  = (q << len) | (v & ((32'd1 << len) - 32'd1));
      qn = qn + len;
    end
  endtask

  function [31:0] rbits;
    input integer len;
    integer k;
    reg [31:0] r;
    begin
      r = 0;
      for (k = 0; k < len; k = k + 1) r[k] = (($urandom % 1000) < dens);
      rbits = r;
    end
  endfunction

  task gen_token;
    begin
      gr = $urandom % 100;
      if (fill == 0) push(0, 1);
      else if (fill == 2) push(rbits(8), 8);
      else if (gr < 20) push(P, 8);                                              // pattern
      else if (gr < 30) push({P, 6'b110001}, 14);                                // two matches sharing 2 bits
      else if (gr < 36) push({P, P}, 16);                                        // back to back
      else if (gr < 50) push(P ^ (32'd1 << ($urandom % 8)), 8);                  // one bit wrong
      else if (gr < 56) push(P ^ (32'd1 << ($urandom % 8)) ^ (32'd1 << ($urandom % 8)), 8);
      else if (gr < 68) begin                                                    // prefix of P then random bits
        gk = 1 + $urandom % 7; gl = 1 + $urandom % 5;
        push(((P >> (8 - gk)) << gl) | rbits(gl), gk + gl);
      end
      else if (gr < 78) begin                                                    // random bits then suffix of P
        gk = 1 + $urandom % 7; gl = 1 + $urandom % 5;
        push((rbits(gl) << gk) | (P & ((32'd1 << gk) - 1)), gk + gl);
      end
      else if (gr < 84) push(P << 1 | ($urandom % 2), 9);                        // P followed by a random bit
      else if (gr < 88) push(($urandom % 2) ? 32'hFFFF : 32'h0000, 4 + $urandom % 12);
      else push(rbits(1 + $urandom % 10), 1 + $urandom % 10);
    end
  endtask

  task run;    // run n clock cycles (enter and leave at posedge+1)
    input integer n;
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) begin
        rplan;
        if (restart) begin
          if (fill == 1 && ($urandom % 100) < inj_pct) begin
            qn = 0; push(7'b1110001, 7);
          end
        end
        if (!rst_at_edge) a = $urandom % 2;
        else begin
          if (qn == 0) gen_token;
          a = q[qn - 1];
          qn = qn - 1;
        end
        rexec;
        @(posedge clk); #1;
      end
    end
  endtask

  integer j, k, ph;

  initial begin
    rst_n = 1'b1; a = 1'b0; q = 0;
    #1 rst_n = 1'b0;
    @(posedge clk); @(posedge clk); #1;
    rst_n = 1'b1; chk_en = 1'b1;

    // directed: pattern alone, then with all-zero / all-one surroundings
    fill = 0;
    run(12);
    push(P, 8); run(8 + 10);
    push(P, 8); run(8 + 10);
    push({P, 6'b110001}, 14); run(14 + 10);            // overlapping pair
    push({P, P}, 16); run(16 + 10);                    // back to back
    for (j = 0; j < 8; j = j + 1) begin                // each single-bit near miss
      push(P ^ (32'd1 << j), 8); run(8 + 10);
    end
    for (j = 0; j < 256; j = j + 1) begin              // every 8-bit window value once
      push(j, 8); run(8 + 2);
    end
    // directed: pattern interrupted by reset at every position, then the rest follows
    for (k = 1; k < 8; k = k + 1) begin
      for (j = 0; j < 3; j = j + 1) begin
        fill = 0; run(10);
        push(P >> (8 - k), k); run(k);                   // first k bits of the pattern
        force_rst = 2; push(P & ((32'd1 << (8 - k)) - 1), 8 - k); run(8 - k + 14);
        // continuation after the reset must not complete a match (register was cleared)
      end
    end
    // directed: after a reset the cleared register supplies the leading 0 of the pattern
    for (j = 0; j < 6; j = j + 1) begin
      fill = 0; run(9 + j);
      force_rst = 2; run(3);
      push(7'b1110001, 7); run(7 + 12);
    end
    // directed: reset right after / during the match cycle
    for (j = 0; j < 12; j = j + 1) begin
      fill = 0; run(10);
      push(P, 8); run(8 + (j % 4));
      force_rst = 2 + (j % 2); run(5);
      fill = 0; run(10);
    end

    // random phases
    fill = 1;
    for (ph = 0; ph < 10; ph = ph + 1) begin
      dens = 500;
      case (ph)
        0: begin p_rst = 0;   fill = 1; end
        1: begin p_rst = 12;  fill = 1; end
        2: begin p_rst = 40;  fill = 1; end
        3: begin p_rst = 0;   fill = 2; dens = 500; end
        4: begin p_rst = 20;  fill = 2; dens = 300; end
        5: begin p_rst = 20;  fill = 2; dens = 700; end
        6: begin p_rst = 100; fill = 1; end
        7: begin p_rst = 0;   fill = 1; end
        8: begin p_rst = 25;  fill = 2; dens = 650; end
        9: begin p_rst = 30;  fill = 1; end
      endcase
      rn_lo = 2; rn_hi = 5;
      run(4000);
    end
    p_rst = 0; fill = 0;
    run(40);
    $finish;
  end

  initial begin
    #5000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
