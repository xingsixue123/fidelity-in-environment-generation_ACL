`timescale 1ns/1ps
// Testbench: "0110" detector with data_valid, Moore match (state ACC), non-overlapping, sync or async reset tolerated
module tb;
  // Reset kind (sync/async) is not stated, and "match from the current state only" (Moore) vs "rst_n = 0 -> match = 0" can be
  // met by a synchronous-reset design only after the next edge: the cycle in which reset is asserted is not compared (TOL=1),
  // reset always spans >= 1 clock edge and there are no sub-cycle glitches, so sync and async designs clear identically.
  localparam TOL = 1;

  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg  rst_n;
  reg  data, data_valid;
  wire match_r, match_d;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_r));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_d));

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
            $display("ERR t=%0t rst_n=%b data=%b valid=%b : exp match=%b got match=%b", $time, rst_n, data, data_valid, match_r, match_d);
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
  // reset controller (no glitches)
  // ------------------------------------------------------------------
  integer edges_left  = 0;
  reg     ev_assert   = 1'b0, ev_release = 1'b0;
  integer ev_a = 1, ev_rel = 1;
  reg     restart     = 1'b0;
  reg     rst_at_edge = 1'b1;
  integer force_rst   = 0;
  integer p_rst       = 0;
  integer rn_lo = 1, rn_hi = 4;
  integer tmp_i;

  task rplan;   // called at posedge+1
    begin
      ev_assert = 1'b0; ev_release = 1'b0; restart = 1'b0;
      if (!rst_n) begin
        edges_left = edges_left - 1;
        if (edges_left <= 0) begin
          ev_release = 1'b1; restart = 1'b1; rst_at_edge = 1'b1;
          tmp_i = $urandom % 7;  ev_rel = (tmp_i < 3) ? tmp_i + 1 : tmp_i + 2;
        end else rst_at_edge = 1'b0;
      end else if (force_rst > 0 || (p_rst > 0 && ($urandom % 1000) < p_rst)) begin
        ev_assert = 1'b1; rst_at_edge = 1'b0;
        tmp_i = $urandom % 6;  ev_a = (tmp_i < 3) ? tmp_i + 1 : tmp_i + 2;
        edges_left = (force_rst > 0) ? force_rst : rn_lo + $urandom % (rn_hi - rn_lo + 1);
        force_rst = 0;
      end else rst_at_edge = 1'b1;
    end
  endtask

  task rexec;
    begin
      if (ev_assert) begin
        if (ev_a > 1) #(ev_a - 1);
        rst_n = 1'b0;
        if (TOL) skip = 1'b1;
      end else if (ev_release) begin
        if (ev_rel > 1) #(ev_rel - 1);
        rst_n = 1'b1;
      end
    end
  endtask

  // ------------------------------------------------------------------
  // stream generator
  // ------------------------------------------------------------------
  reg [127:0] q;
  integer     qn = 0;
  integer     fill = 1;        // 1: token mix, 2: iid bits
  integer     dens = 500;
  integer     vpct = 100;      // probability (%) that data_valid is high in a cycle
  integer     inj_pct = 40;
  integer     gr, gk, gl;
  reg         vld, nb;

  task push;
    input [63:0] v;
    input integer len;
    begin
      q  = (q << len) | (v & ((64'd1 << len) - 64'd1));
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
      if (fill == 2) push(rbits(6), 6);
      else if (gr < 22) push(4'b0110, 4);
      else if (gr < 30) begin push(4'b0110, 4); push(4'b0110, 4); end
      else if (gr < 38) push(7'b0110110, 7);                          // overlapped detection must NOT fire a second time
      else if (gr < 43) push(10'b0110110110, 10);
      else if (gr < 48) push(5'b00110, 5);
      else if (gr < 52) push(6'b010110, 6);
      else if (gr < 56) push(5'b01110, 5);
      else if (gr < 60) push(5'b01100, 5);
      else if (gr < 64) push(8'b01100110, 8);
      else if (gr < 76) push(4'b0110 ^ (4'd1 << ($urandom % 4)), 4);   // one bit wrong
      else if (gr < 86) begin                                          // prefix of the pattern, then random bits
        gk = 1 + $urandom % 3; gl = 1 + $urandom % 4;
        push(((4'b0110 >> (4 - gk)) << gl) | rbits(gl), gk + gl);
      end
      else if (gr < 90) push(($urandom % 2) ? 64'hFF : 64'h00, 2 + $urandom % 6);
      else push(rbits(1 + $urandom % 8), 1 + $urandom % 8);
    end
  endtask

  task run;    // run n clock cycles (enter and leave at posedge+1)
    input integer n;
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) begin
        rplan;
        if (restart && fill == 1 && ($urandom % 100) < inj_pct) begin qn = 0; push(4'b0110, 4); end
        if (!rst_at_edge) begin
          data = $urandom % 2; data_valid = $urandom % 2;
        end else begin
          vld = (($urandom % 100) < vpct);
          if (qn == 0) gen_token;
          nb = q[qn - 1];
          if (vld) begin data = nb; qn = qn - 1; end
          else     data = (($urandom % 4) < 2) ? nb : ~nb;   // invalid data is often exactly the bit that would be needed
          data_valid = vld;
        end
        rexec;
        @(posedge clk); #1;
      end
    end
  endtask

  integer j, k, ph, rep;

  initial begin
    rst_n = 1'b1; data = 1'b0; data_valid = 1'b0; q = 0;
    #1 rst_n = 1'b0;
    @(posedge clk); @(posedge clk); #1;
    rst_n = 1'b1; chk_en = 1'b1;

    // directed, full-rate valid
    fill = 1; vpct = 100;
    push(4'b0110, 4); run(4 + 5);
    push(4'b0110, 4); run(4 + 5);
    push(8'b01100110, 8); run(8 + 5);                  // back to back
    push(7'b0110110, 7); run(7 + 5);                   // overlapped second detection must be absent
    push(10'b0110110110, 10); run(10 + 5);
    push(5'b00110, 5); run(5 + 5);
    push(6'b001110, 6); run(6 + 5);
    push(6'b010110, 6); run(6 + 5);
    push(6'b011110, 6); run(6 + 5);
    push(5'b01110, 5); run(5 + 5);
    push(5'b01100, 5); run(5 + 5);
    for (j = 0; j < 4; j = j + 1) begin push(4'b0110 ^ (4'd1 << j), 4); run(4 + 4); push(4'b0110, 4); run(4 + 4); end
    for (j = 0; j < 256; j = j + 1) begin push(j, 8); run(8 + 1); end

    // directed: invalid cycles at every position of a pattern, with random data; detection restarts after an invalid accept cycle
    for (k = 0; k < 6; k = k + 1) begin
      for (rep = 0; rep < 12; rep = rep + 1) begin
        fill = 1; vpct = 100;
        run(3);
        // gap of invalid cycles inserted before bit k (k = 0..3 inside, 4 = in the accept cycle, 5 = after it)
        push(4'b0110, 4);
        if (k < 4) run(k);
        vpct = 0; run(1 + rep % 3); vpct = 100;
        run(4 - (k < 4 ? k : 4) + 4);
        if (k == 5) begin vpct = 0; run(2); vpct = 100; end
        // 0110 0110 with an invalid cycle exactly in the accept cycle
        push(8'b01100110, 8); run(4);
        vpct = 0; run(1); vpct = 100; run(4 + 3);
        push(8'b01100110, 8); run(4);
        run(4 + 3);
      end
    end

    // directed: reset in the accept cycle (async/sub-cycle phases), and at every pattern position
    for (rep = 0; rep < 60; rep = rep + 1) begin
      fill = 1; vpct = 100; run(6);
      push(4'b0110, 4); run(4);
      force_rst = 1 + (rep % 3); run(6 + rep % 3);
      push(4'b0110, 4); run(4 + 6);
    end
    for (k = 1; k < 4; k = k + 1) begin
      for (rep = 0; rep < 6; rep = rep + 1) begin
        fill = 1; vpct = 100; run(6);
        push(4'b0110 >> (4 - k), k); run(k);
        force_rst = 1 + (rep % 2);
        push(4'b0110 & ((4'd1 << (4 - k)) - 1), 4 - k); run(4 - k + 8);   // continuation must NOT complete a match
        push(4'b0110, 4); run(8);
      end
    end
    // reset then the pattern right away (the reset state must be 'no prefix'): 110 after reset, 0110 after reset
    for (rep = 0; rep < 20; rep = rep + 1) begin
      fill = 1; vpct = 100; run(8);
      force_rst = 1 + rep % 3; run(2);
      if (rep % 2) push(3'b110, 3); else push(4'b0110, 4);
      run(8);
    end

    // random phases with several valid densities
    for (ph = 0; ph < 12; ph = ph + 1) begin
      dens = 500; rn_lo = 1; rn_hi = 4; fill = 1;
      case (ph)
        0:  begin vpct = 100; p_rst = 0;  end
        1:  begin vpct = 100; p_rst = 20; end
        2:  begin vpct = 90;  p_rst = 10; end
        3:  begin vpct = 70;  p_rst = 20; end
        4:  begin vpct = 50;  p_rst = 0;  end
        5:  begin vpct = 30;  p_rst = 15; end
        6:  begin vpct = 10;  p_rst = 5;  end
        7:  begin vpct = 100; p_rst = 0;  fill = 2; dens = 500; end
        8:  begin vpct = 80;  p_rst = 20; fill = 2; dens = 400; end
        9:  begin vpct = 60;  p_rst = 20; fill = 2; dens = 600; end
        10: begin vpct = 100; p_rst = 80; end
        11: begin vpct = 50;  p_rst = 60; end
      endcase
      run(4000);
    end
    p_rst = 0; vpct = 100; fill = 1;
    run(40);
    $finish;
  end

  initial begin
    #8000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
