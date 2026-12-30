`timescale 1ns/1ps
// Testbench: 011XXX110 detector, match has two cycles of latency, asynchronous active-low reset
module tb;
  localparam TOL = 0;   // prompt: reset asynchronous -> asynchronous assertion is checked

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
  reg     force_gl    = 1'b0;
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
        if (force_gl || (force_rst == 0 && glitch_pct > 0 && ($urandom % 100) < glitch_pct)) begin
          ev_glitch = 1'b1; restart = 1'b1; rst_at_edge = 1'b1;
          ev_a = 1 + $urandom % 3; ev_rel = 5 + $urandom % 4;
          force_rst = 0; force_gl = 1'b0;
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
  // bit stream generator (queue q, consumed from q[qn-1])
  // ------------------------------------------------------------------
  reg [255:0] q;
  integer     qn = 0;
  integer     fill = 1;       // 0: idle zeros, 1: token mix, 2: iid bits
  integer     dens = 500;
  integer     inj_pct = 40;
  integer     gr, gk, gl, gi, since;
  reg [8:0]   pv, pw;
  reg [1:0]   f2, l2;
  reg         abit;

  function [8:0] patv;      // pattern with given 3 middle bits
    input [2:0] m;
    patv = {3'b011, m, 3'b110};
  endfunction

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

  task push_overlap;     // two patterns sharing k bits (k = 1..8) if consistent
    integer k, tries;
    reg ok;
    reg [8:0] p1, p2;
    reg [17:0] comb;
    begin
      ok = 1'b0;
      for (tries = 0; tries < 30 && !ok; tries = tries + 1) begin
        k  = 1 + $urandom % 8;
        p1 = patv($urandom);
        p2 = patv($urandom);
        // last k bits of p1 must equal first k bits of p2
        if ((p1 & ((9'd1 << k) - 9'd1)) == (p2 >> (9 - k))) begin
          ok = 1'b1;
          comb = {p1, 9'd0} >> k | {9'd0, p2 & ((9'd1 << (9 - k)) - 9'd1)};
          push(comb, 18 - k);
        end
      end
      if (!ok) push(patv($urandom), 9);
    end
  endtask

  task gen_token;
    begin
      gr = $urandom % 100;
      if (fill == 0) push(0, 1);
      else if (fill == 2) push(rbits(8), 8);
      else if (gr < 24) push(patv($urandom), 9);
      else if (gr < 30) begin push(patv($urandom), 9); push(patv($urandom), 9); end
      else if (gr < 38) push_overlap;
      else if (gr < 52) push(patv($urandom) ^ (64'd1 << ($urandom % 9)), 9);                 // one bit wrong (any position)
      else if (gr < 58) push(patv($urandom) ^ (64'd1 << ($urandom % 9)) ^ (64'd1 << ($urandom % 9)), 9);
      else if (gr < 70) begin                                                              // prefix of pattern then random
        gk = 1 + $urandom % 8; gl = 1 + $urandom % 6;
        push(((patv($urandom) >> (9 - gk)) << gl) | rbits(gl), gk + gl);
      end
      else if (gr < 80) begin                                                              // random then suffix of pattern
        gk = 1 + $urandom % 8; gl = 1 + $urandom % 6;
        push((rbits(gl) << gk) | (patv($urandom) & ((64'd1 << gk) - 1)), gk + gl);
      end
      else if (gr < 86) push(patv($urandom) << 1 | ($urandom % 2), 10);
      else if (gr < 90) push(($urandom % 2) ? 64'hFFFF : 64'h0000, 3 + $urandom % 12);
      else push(rbits(1 + $urandom % 12), 1 + $urandom % 12);
    end
  endtask

  // The prompt does not give the value the shift register takes on reset. A design that clears it to 0 and one that
  // sets it to all-ones differ only when the stream a1..a8 after reset has a1a2=11 and a6a7a8=110. Never apply that.
  reg [7:0] hist;

  task run;    // run n clock cycles (enter and leave at posedge+1)
    input integer n;
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) begin
        rplan;
        if (restart) begin
          since = 0; hist = 0;
          if (fill == 1 && ($urandom % 100) < inj_pct) begin qn = 0; push(patv($urandom), 9); end
        end
        if (!rst_at_edge) begin a = $urandom % 2; since = 0; hist = 0; end
        else begin
          if (qn == 0) gen_token;
          abit = q[qn - 1];
          qn = qn - 1;
          since = since + 1;
          hist = {hist[6:0], abit};
          if (since == 8 && hist[7:6] == 2'b11 && hist[2:0] == 3'b110) begin abit = 1'b1; hist[0] = 1'b1; end
          a = abit;
        end
        rexec;
        @(posedge clk); #1;
      end
    end
  endtask

  integer j, k, ph, rep;

  initial begin
    rst_n = 1'b1; a = 1'b0; q = 0; since = 100; hist = 0;
    #1 rst_n = 1'b0;
    @(posedge clk); @(posedge clk); #1;
    rst_n = 1'b1; chk_en = 1'b1;
    since = 100;

    // directed: patterns with all middle values, alone, in idle (zero) surroundings
    fill = 0; run(12);
    for (j = 0; j < 8; j = j + 1) begin push(patv(j), 9); run(9 + 8); end
    // back-to-back and overlapped patterns
    push({patv(3'b101), patv(3'b010), patv(3'b111)}, 27); run(27 + 8);
    for (j = 0; j < 40; j = j + 1) begin push_overlap; run(18 + 6); end
    // every single-bit near miss (each of the 9 positions, all middle bits flipped too)
    for (j = 0; j < 9; j = j + 1) begin
      push(patv(3'b101) ^ (64'd1 << j), 9); run(9 + 8);
      push(patv(3'b010) ^ (64'd1 << j), 9); run(9 + 8);
    end
    // reset in every position inside the pattern, continuation afterwards (the old bits must be forgotten)
    for (k = 1; k < 9; k = k + 1) begin
      for (rep = 0; rep < 3; rep = rep + 1) begin
        fill = 0; run(10);
        pv = patv($urandom);
        push(pv >> (9 - k), k); run(k);
        force_rst = 1 + (rep % 2); push(pv & ((9'd1 << (9 - k)) - 9'd1), 9 - k); run(9 - k + 14);
      end
    end
    // reset sweep around the match cycles (asserted at random sub-cycle phases) incl. sub-cycle glitches
    for (j = 0; j < 14; j = j + 1) begin
      for (rep = 0; rep < 4; rep = rep + 1) begin
        fill = 0; run(10);
        push(patv($urandom), 9); run(9 + j % 7);
        if (rep >= 2) force_gl = 1'b1;
        force_rst = 1 + (rep % 2); run(8);
      end
    end
    // pattern starting at the very first input after a reset
    for (j = 0; j < 16; j = j + 1) begin
      fill = 0; run(11);
      force_rst = 1 + (j % 3); run(2 + (j % 3));
      push(patv($urandom), 9); run(9 + 8);
    end

    // random phases
    fill = 1;
    for (ph = 0; ph < 10; ph = ph + 1) begin
      dens = 500; rn_lo = 1; rn_hi = 4; glitch_pct = 0;
      case (ph)
        0: begin p_rst = 0;   fill = 1; end
        1: begin p_rst = 15;  fill = 1; glitch_pct = 30; end
        2: begin p_rst = 40;  fill = 1; glitch_pct = 30; end
        3: begin p_rst = 0;   fill = 2; dens = 500; end
        4: begin p_rst = 20;  fill = 2; dens = 350; glitch_pct = 20; end
        5: begin p_rst = 20;  fill = 2; dens = 650; glitch_pct = 20; end
        6: begin p_rst = 100; fill = 1; glitch_pct = 40; end
        7: begin p_rst = 0;   fill = 1; end
        8: begin p_rst = 25;  fill = 2; dens = 600; end
        9: begin p_rst = 30;  fill = 1; glitch_pct = 50; end
      endcase
      run(4000);
    end
    p_rst = 0; glitch_pct = 0; fill = 0;
    run(40);
    $finish;
  end

  initial begin
    #6000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
