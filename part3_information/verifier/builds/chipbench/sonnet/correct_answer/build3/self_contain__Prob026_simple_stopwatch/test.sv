`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n;
  wire [5:0] r_sec, r_min, d_sec, d_min;

  RefModule rm  (.clk(clk), .rst_n(rst_n), .second(r_sec), .minute(r_min));
  TopModule dut (.clk(clk), .rst_n(rst_n), .second(d_sec), .minute(d_min));

  integer errors = 0, samples = 0;
  reg chk_en = 1'b0;

  task automatic check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if ({r_min, r_sec} !== {d_min, d_sec}) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ref min=%0d sec=%0d dut min=%0d sec=%0d", $time, r_min, r_sec, d_min, d_sec);
        end
      end
    end
  endtask

  always @(posedge clk) begin #4.5 check(); #5 check(); end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #20000000; $display("TIMEOUT"); $finish; end

  task automatic run(input integer n);
    begin repeat (n) @(posedge clk); #1; end
  endtask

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

  integer k, j, n, hold;
  initial begin
    rst_n = 1'b1;
    #2 rst_n = 1'b0;
    chk_en = 1'b1;
    #35;
    rst_n = 1'b1;
    @(posedge clk); #1;
    // run 1: all the way to minute 60 (first stop at edge 3601) and a long time in the paused state
    run(3750);
    // reset out of the paused state (async, mid cycle), then a short run
    do_reset(5, 1, 3);
    run(130);
    // reset right around every second boundary of the first two minutes (59,60,61,62 / 119..122 edges)
    for (k = 55; k <= 65; k = k + 1) begin
      do_reset(3, 1, 2); run(k);
      do_reset(6, 2, 5); run(k + 60);
    end
    // reset after every number of edges in the first 130 edges
    for (k = 0; k < 130; k = k + 1) begin
      do_reset(2 + (k % 7), 1 + (k % 3), 1 + (k % 8));
      run(k);
    end
    // glitches
    for (k = 0; k < 130; k = k + 3) begin
      do_reset(2 + (k % 5), 0, 1 + (k % 3));
      run(k);
    end
    // run 2: stop at minute 60, but reset in the last minute, just before and just after the stop
    do_reset(3, 1, 3);
    run(3598);          // 3598 edges after the first edge post reset -> just before the stop
    for (k = 0; k < 8; k = k + 1) begin
      run(1);
    end
    do_reset(4, 1, 4);
    run(3600);          // exactly at the stop edge boundary
    run(7);
    do_reset(4, 2, 4);
    run(3595);
    do_reset(7, 1, 2);
    run(3603);
    run(70);
    // reset during later minutes (second/minute both non-trivial)
    for (j = 0; j < 12; j = j + 1) begin
      do_reset(2 + (j % 7), 1 + (j % 2), 1 + (j % 8));
      n = $urandom_range(61, 3600);
      run(n);
    end
    // random resets
    for (j = 0; j < 200; j = j + 1) begin
      hold = $urandom_range(0, 3);
      do_reset($urandom_range(2, 8), hold, (hold == 0) ? 1 : $urandom_range(1, 8));
      case ($urandom_range(0, 3))
        0: n = $urandom_range(0, 20);
        1: n = $urandom_range(40, 130);
        2: n = $urandom_range(100, 400);
        3: n = $urandom_range(0, 1000);
      endcase
      run(n);
    end
    // final: run to the stop once more and sit in the paused state
    do_reset(3, 3, 6);
    run(7000);          // more than 3000 clocks inside the paused state
    $finish;
  end
endmodule
