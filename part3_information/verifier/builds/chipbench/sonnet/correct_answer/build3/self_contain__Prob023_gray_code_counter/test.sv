`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n;
  wire [3:0] r_gray, d_gray;

  RefModule rm  (.clk(clk), .rst_n(rst_n), .gray_out(r_gray));
  TopModule dut (.clk(clk), .rst_n(rst_n), .gray_out(d_gray));

  integer errors = 0, samples = 0;
  reg chk_en = 1'b0;

  task automatic check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (r_gray !== d_gray) begin
          errors = errors + 1;
          if (errors <= 10) $display("ERR t=%0t ref=%b dut=%b", $time, r_gray, d_gray);
        end
      end
    end
  endtask

  always @(posedge clk) begin #4.5 check(); #5 check(); end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #3000000; $display("TIMEOUT"); $finish; end

  // ---------------- stimulus helpers (all start/end at posedge+1) ----------------
  task automatic run(input integer n);
    begin repeat (n) @(posedge clk); #1; end
  endtask

  // assert at posedge+a (a>=2), stay low for 'hold' clock edges, release rel ns after the
  // last held edge (hold==0: low pulse of rel ns without any clock edge), then pass one edge
  task automatic do_reset(input integer a, input integer hold, input integer rel);
    begin
      #(a-1) rst_n = 1'b0;
      if (hold == 0) begin
        #((a + rel > 9) ? (9 - a) : rel) rst_n = 1'b1;   // glitch: no clock edge inside the low pulse
      end else begin
        repeat (hold) @(posedge clk);
        #(rel) rst_n = 1'b1;
      end
      @(posedge clk); #1;
    end
  endtask

  integer k, j, n, seed;
  initial begin
    rst_n = 1'b1;
    #2 rst_n = 1'b0;
    chk_en = 1'b1;
    #33;                       // t=35 (posedge) ... hold reset over several edges
    #2 rst_n = 1'b1;           // release between edges
    @(posedge clk); #1;
    // plain run: several full wraps (32 clocks per wrap)
    run(150);
    // reset after every possible number of edges (both phases of the two-cycle cadence)
    for (k = 0; k < 40; k = k + 1) begin
      do_reset(2 + (k % 7), 1 + (k % 3), 1 + (k % 8));
      run(k);
    end
    // reset glitches (no clock edge inside the low pulse), both phases
    for (k = 0; k < 40; k = k + 1) begin
      do_reset(2 + (k % 5), 0, 1 + (k % 3));
      run(k);
    end
    // reset asserted just before an edge / just after an edge, held 1..3 edges
    for (k = 0; k < 36; k = k + 1) begin
      do_reset((k % 2) ? 8 : 2, 1 + (k % 3), (k % 4) ? 8 : 1);
      run(2 + k);
    end
    // reset while the output is non-zero at every gray value, with long runs between
    for (k = 0; k < 34; k = k + 1) begin
      run(k);
      do_reset(3, 2, 4);
      run(3);
    end
    // random
    for (j = 0; j < 400; j = j + 1) begin
      n = $urandom_range(0, 40);
      run(n);
      case ($urandom_range(0, 3))
        0: do_reset($urandom_range(2, 8), 0, $urandom_range(1, 1));
        1: do_reset($urandom_range(2, 7), 1, $urandom_range(1, 8));
        2: do_reset($urandom_range(2, 8), 2, $urandom_range(1, 8));
        3: do_reset($urandom_range(2, 8), $urandom_range(3, 5), $urandom_range(1, 8));
      endcase
    end
    run(300);
    $finish;
  end
endmodule
