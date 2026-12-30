`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n;
  wire [3:0] r_q, d_q;

  RefModule rm  (.clk(clk), .rst_n(rst_n), .Q(r_q));
  TopModule dut (.clk(clk), .rst_n(rst_n), .Q(d_q));

  integer errors = 0, samples = 0;
  reg chk_en = 1'b0;

  task automatic check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (r_q !== d_q) begin
          errors = errors + 1;
          if (errors <= 10) $display("ERR t=%0t ref=%b dut=%b", $time, r_q, d_q);
        end
      end
    end
  endtask

  always @(posedge clk) begin #4.5 check(); #5 check(); end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #3000000; $display("TIMEOUT"); $finish; end

  task automatic run(input integer n);
    begin repeat (n) @(posedge clk); #1; end
  endtask

  // assert at posedge+a, stay low for 'hold' clock edges (0 = glitch without a clock edge),
  // release 'rel' ns after the last held edge, then pass one clock edge with reset high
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

  integer k, j, n;
  initial begin
    rst_n = 1'b1;
    #2 rst_n = 1'b0;
    chk_en = 1'b1;
    #35;
    rst_n = 1'b1;
    @(posedge clk); #1;
    run(120);                   // 15 full cycles of 8 states
    // reset after every number of edges (all 8 states, both clock phases)
    for (k = 0; k < 34; k = k + 1) begin
      do_reset(2 + (k % 7), 1 + (k % 3), 1 + (k % 8));
      run(k);
    end
    // glitch resets (no clock edge inside the low pulse)
    for (k = 0; k < 34; k = k + 1) begin
      do_reset(2 + (k % 5), 0, 1 + (k % 3));
      run(k);
    end
    // reset right before / right after a clock edge
    for (k = 0; k < 24; k = k + 1) begin
      do_reset((k % 2) ? 8 : 2, 1 + (k % 3), (k % 4) ? 8 : 1);
      run(1 + k);
    end
    // random
    for (j = 0; j < 400; j = j + 1) begin
      n = $urandom_range(0, 20);
      run(n);
      case ($urandom_range(0, 3))
        0: do_reset($urandom_range(2, 8), 0, 1);
        1: do_reset($urandom_range(2, 7), 1, $urandom_range(1, 8));
        2: do_reset($urandom_range(2, 8), 2, $urandom_range(1, 8));
        3: do_reset($urandom_range(2, 8), $urandom_range(3, 5), $urandom_range(1, 8));
      endcase
    end
    run(200);
    $finish;
  end
endmodule
