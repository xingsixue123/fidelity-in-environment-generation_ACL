`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n, mode;
  wire [3:0] r_num, d_num;
  wire r_zero, d_zero;

  RefModule rm  (.clk(clk), .rst_n(rst_n), .mode(mode), .number(r_num), .zero(r_zero));
  TopModule dut (.clk(clk), .rst_n(rst_n), .mode(mode), .number(d_num), .zero(d_zero));

  integer errors = 0, samples = 0;
  reg chk_en = 1'b0;

  task automatic check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if ({r_num, r_zero} !== {d_num, d_zero}) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t mode=%b ref num=%0d zero=%b dut num=%0d zero=%b", $time, mode, r_num, r_zero, d_num, d_zero);
        end
      end
    end
  endtask

  always @(posedge clk) begin #4.5 check(); #5 check(); end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #6000000; $display("TIMEOUT"); $finish; end

  // all tasks start and end at posedge+1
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

  // run n cycles with mode = 1 with probability p/16 each cycle
  task automatic rnd_mode(input integer n, input integer p);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) begin
        mode = ($urandom_range(0, 15) < p);
        run(1);
      end
    end
  endtask

  // mode follows a pattern with a given run length for each value
  task automatic runlen_mode(input integer n, input integer l1, input integer l0);
    integer i, c;
    begin
      c = 0; mode = 1'b1;
      for (i = 0; i < n; i = i + 1) begin
        run(1);
        c = c + 1;
        if (mode && c >= l1) begin mode = 1'b0; c = 0; end
        else if (!mode && c >= l0) begin mode = 1'b1; c = 0; end
      end
    end
  endtask

  integer k, j, n, p;
  initial begin
    rst_n = 1'b1; mode = 1'b1;
    #2 rst_n = 1'b0;
    chk_en = 1'b1;
    #35;
    rst_n = 1'b1;
    @(posedge clk); #1;
    // pure up for several wraps, pure down for several wraps
    mode = 1; run(45);
    mode = 0; run(45);
    // reset then first move down / first move up
    mode = 0; do_reset(3, 2, 3); run(25);
    mode = 1; do_reset(3, 2, 3); run(25);
    // reset while counting both ways, hitting every value
    for (k = 0; k < 24; k = k + 1) begin
      mode = k[0];
      do_reset(2 + (k % 7), 1 + (k % 3), 1 + (k % 8));
      mode = k[1];
      run(k);
    end
    for (k = 0; k < 24; k = k + 1) begin
      mode = (k % 3) != 0;
      do_reset(2 + (k % 6), 0, 1 + (k % 3));
      run(k);
    end
    // mode toggling at every cycle and with different run lengths (stays near the same few values)
    mode = 1; do_reset(4, 1, 2);
    for (k = 0; k < 120; k = k + 1) begin mode = k[0]; run(1); end
    for (k = 0; k < 120; k = k + 1) begin mode = ~k[0]; run(1); end
    for (j = 1; j <= 12; j = j + 1) begin
      do_reset(5, 2, 4);
      runlen_mode(130, j, (j * 7) % 13 + 1);
      do_reset(5, 1, 5);
      runlen_mode(130, (j * 5) % 11 + 1, j);
    end
    // random with different densities of mode=1 and random resets
    for (p = 0; p <= 16; p = p + 1) begin
      rnd_mode(150, p);
      do_reset(2 + (p % 7), 1 + (p % 2), 1 + (p % 8));
      rnd_mode(40, p);
    end
    for (j = 0; j < 400; j = j + 1) begin
      rnd_mode($urandom_range(1, 30), $urandom_range(0, 16));
      case ($urandom_range(0, 3))
        0: do_reset($urandom_range(2, 8), 0, 1);
        1: do_reset($urandom_range(2, 7), 1, $urandom_range(1, 8));
        2: do_reset($urandom_range(2, 8), 2, $urandom_range(1, 8));
        3: do_reset($urandom_range(2, 8), $urandom_range(3, 5), $urandom_range(1, 8));
      endcase
    end
    rnd_mode(500, 8);
    $finish;
  end
endmodule
