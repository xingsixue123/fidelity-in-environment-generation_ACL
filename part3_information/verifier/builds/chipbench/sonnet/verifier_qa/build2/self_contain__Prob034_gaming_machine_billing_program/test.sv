`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg        rst_n, set, boost;
  reg  [9:0] money;
  wire [9:0] rem_ref, rem_dut;
  wire       y_ref, r_ref, y_dut, r_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                   .remain(rem_ref), .yellow(y_ref), .red(r_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                   .remain(rem_dut), .yellow(y_dut), .red(r_dut));

  // reference X (and only reference X) is "don't care" per bit (wildcard equality, vectorised)
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({244'b0, rem_ref, y_ref, r_ref}, {244'b0, rem_dut, y_dut, r_dut})) errors = errors + 1;
      #5;
    end
  end

  // one clock slot: inputs 2 ns after the posedge
  task ap(input s, input b, input [9:0] mn);
    begin @(posedge clk); #2; set = s; boost = b; money = mn; end
  endtask

  // mid-run asynchronous reset event, called on the 2 ns-after-posedge grid; returns on a grid
  //   kind 0: glitch  : low from +3 to +8 (no clock edge inside)
  //   kind 1: spans ncy posedges, released 2 ns after the last one
  //   kind 2: spans ncy posedges, released 7 ns after the last one
  //   kind 3: asserted at +6 (after the negedge), spans ncy posedges, released 2 ns after the last one
  // the data inputs keep arbitrary values (random) while reset is low
  task rst_event(input integer kd, input integer ncy);
    integer j;
    begin
      if (kd == 3) #4; else #1;
      rst_n = 1'b0;
      set = $urandom; boost = $urandom; money = $urandom;
      if (kd == 0) begin
        #5; rst_n = 1'b1;
        @(posedge clk); #2;
      end else if (kd == 1 || kd == 3) begin
        for (j = 0; j < ncy; j = j + 1) begin @(posedge clk); #2; end
        rst_n = 1'b1;
      end else begin
        for (j = 0; j < ncy; j = j + 1) begin @(posedge clk); end
        #7; rst_n = 1'b1;
        @(posedge clk); #2;
      end
    end
  endtask

  integer n, m, k, v, kind, bm, run_len;
  reg bst;
  reg [9:0] mn;
  initial begin
    rst_n <= 1'b0; set <= 1'b0; boost <= 1'b0; money <= 10'd0;     // reset asserted from t = 0
    @(posedge clk); #2;
    set = 1'b1; money = 10'd5; boost = 1'b1;                       // inputs active while in reset: reset wins
    @(posedge clk); #2;                                             // t = 17: release
    rst_n = 1'b1; set = 1'b0; boost = 1'b0; money = 10'd0;

    // 1. idle from reset: remain 0, both modes (red depends on boost: remain < 1 / remain < 2)
    for (n = 0; n < 6; n = n + 1) ap(0, 0, 10'd0);
    for (n = 0; n < 6; n = n + 1) ap(0, 1, 10'd0);
    for (n = 0; n < 8; n = n + 1) ap(0, n[0], 10'd0);
    for (n = 0; n < 6; n = n + 1) ap(0, n[1], 10'd37);              // money ignored without set

    // 2. small balances: charge v (0..16) from empty, then discount with constant / alternating / random boost
    for (v = 0; v <= 16; v = v + 1) begin
      for (bm = 0; bm < 5; bm = bm + 1) begin
        // bring balance to 0 (boost=0 drains, hold at 0 for a couple of cycles)
        for (n = 0; n < 24; n = n + 1) ap(0, 0, $urandom);
        ap(1, bm[0], v);                                            // charging cycle (boost at charge time varies)
        for (n = 0; n < 22; n = n + 1) begin
          case (bm)
            0: bst = 1'b0;
            1: bst = 1'b1;
            2: bst = n[0];
            3: bst = ~n[0];
            default: bst = $urandom;
          endcase
          ap(0, bst, $urandom);
        end
      end
    end
    // boost-only drains from every start value (odd values stick at 1)
    for (v = 0; v <= 20; v = v + 1) begin
      for (n = 0; n < 24; n = n + 1) ap(0, 0, 10'd0);
      ap(1, 1, v);
      for (n = 0; n < 14; n = n + 1) ap(0, 1, 10'd0);
    end

    // 3. charging while a balance remains, charging with money = 0, back-to-back charging, set + boost together
    for (n = 0; n < 24; n = n + 1) ap(0, 0, 10'd0);
    ap(1, 0, 10'd3); ap(1, 0, 10'd0); ap(1, 1, 10'd0); ap(1, 1, 10'd2); ap(1, 0, 10'd1);
    ap(0, 0, 0); ap(0, 0, 0); ap(1, 1, 10'd9); ap(0, 1, 0); ap(1, 1, 10'd1); ap(0, 1, 0); ap(0, 1, 0);
    ap(1, 0, 10'd11); ap(1, 1, 10'd9); ap(0, 1, 0); ap(0, 0, 0); ap(1, 0, 10'd0); ap(0, 0, 0);
    for (n = 0; n < 30; n = n + 1) ap(0, n[2], 0);
    // thresholds: balance 10 / 9 / 2 / 1 / 0 reached exactly, both modes at each
    for (k = 0; k < 2; k = k + 1) begin
      for (v = 0; v < 8; v = v + 1) begin
        case (v) 0: m = 12; 1: m = 11; 2: m = 10; 3: m = 9; 4: m = 3; 5: m = 2; 6: m = 1; default: m = 0; endcase
        for (n = 0; n < 20; n = n + 1) ap(0, 0, 0);
        ap(1, 0, m);                                                // remain = m; set again with boost sampled at the edge
        ap(0, k[0], 0);                                             // first discount cycle in one mode
        ap(0, ~k[0], 0);                                            // then the other mode
        ap(0, k[0], 0); ap(0, ~k[0], 0); ap(0, 0, 0); ap(0, 1, 0); ap(0, 1, 0); ap(0, 0, 0);
      end
    end

    // 4. overflow of the 10-bit balance (wrap modulo 1024, no saturation)
    for (n = 0; n < 24; n = n + 1) ap(0, 0, 0);
    ap(1, 0, 10'd1023); ap(0, 0, 0); ap(1, 0, 10'd1);               // 1022 + 1 -> wraps to 0 ... (balance after the discount cycle)
    ap(0, 0, 0); ap(0, 1, 0); ap(0, 1, 0);
    ap(1, 0, 10'd1023); ap(1, 0, 10'd1023); ap(0, 0, 0); ap(0, 1, 0); ap(0, 0, 0);          // 2046 mod 1024
    ap(1, 1, 10'd512); ap(1, 1, 10'd512); ap(0, 1, 0); ap(0, 1, 0); ap(0, 0, 0);            // 1024 -> 0 .. wrap exactly to 0
    ap(1, 0, 10'd1000); ap(1, 0, 10'd30); ap(0, 0, 0); ap(0, 1, 0);                        // 1030 -> 6
    ap(1, 0, 10'd1000); ap(1, 0, 10'd1000); ap(1, 1, 10'd1000); ap(0, 1, 0); ap(0, 1, 0);  // repeated overflow
    ap(1, 0, 10'd1023); ap(1, 1, 10'd1023); ap(1, 0, 10'd1023); ap(1, 1, 10'd1023); ap(0, 0, 0);
    for (n = 0; n < 24; n = n + 1) ap(0, 0, 0);
    for (n = 0; n < 40; n = n + 1) ap(1, n[0], 10'd1023 - n * 5);
    ap(0, 0, 0); ap(0, 1, 0);

    // 5. directed mid-run resets (balance non-zero, warning lights lit)
    for (kind = 0; kind < 4; kind = kind + 1) begin
      for (n = 0; n < 6; n = n + 1) begin
        ap(1, n[0], 10'd7 + n);
        ap(0, 1, $urandom);
        ap(0, 0, $urandom);
        rst_event(kind, 1 + (n % 3));
        ap(0, n[1], 10'd0); ap(0, 1, 10'd0); ap(1, 0, 10'd4 + n); ap(0, 0, 0); ap(0, 1, 0);
        ap(0, 0, 10'd0); ap(0, 0, 10'd0);
      end
      // reset with a large balance, and reset on a charging cycle
      ap(1, 0, 10'd900); ap(0, 0, 0); ap(0, 0, 0);
      rst_event(kind, 1);
      ap(0, 0, 0); ap(0, 0, 0);
      ap(1, 1, 10'd2); rst_event(kind, 2); ap(0, 1, 0); ap(0, 1, 0);
    end

    // 6. random traffic, several profiles
    for (m = 0; m < 24; m = m + 1) begin
      bst = 1'b0; run_len = 0;
      for (n = 0; n < 700; n = n + 1) begin
        // boost: runs of random length
        if (run_len == 0) begin bst = $urandom; run_len = 1 + ($urandom % ((m % 3 == 0) ? 2 : 12)); end
        run_len = run_len - 1;
        case (m % 8)
          0: mn = $urandom;                                                         // full range
          1: mn = $urandom % 16;                                                    // small
          2: mn = 1 + ($urandom % 30);
          3: mn = 10'd1000 + ($urandom % 24);                                       // very large
          4: mn = ($urandom % 2) ? ($urandom % 4) : $urandom;                       // mixture
          5: mn = $urandom % 4;
          6: mn = $urandom % 200;
          default: mn = $urandom;
        endcase
        case (m % 8)
          0: v = (($urandom % 8) == 0);
          1: v = (($urandom % 12) == 0);
          2: v = (($urandom % 40) == 0);
          3: v = (($urandom % 4) == 0);
          4: v = (($urandom % 6) == 0);
          5: v = (($urandom % 25) == 0);
          6: v = (($urandom % 90) == 0);
          default: v = (($urandom % 2) == 0);
        endcase
        ap(v[0], bst, mn);
        if (m >= 6 && (($urandom % 130) == 0)) rst_event($urandom % 4, 1 + ($urandom % 3));
      end
    end
    // long drain at the end
    for (n = 0; n < 40; n = n + 1) ap(0, 0, 0);
    @(posedge clk); #2;
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
