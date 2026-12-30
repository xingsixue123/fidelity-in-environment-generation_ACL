`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg pass_request = 1'b0;
  wire [7:0] clock_r, clock_d;
  wire red_r, red_d;
  wire yellow_r, yellow_d;
  wire green_r, green_d;

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_r), .red(red_r), .yellow(yellow_r), .green(green_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_d), .red(red_d), .yellow(yellow_d), .green(green_d));
  wire [10:0] rv = {clock_r, red_r, yellow_r, green_r};
  wire [10:0] dv = {clock_d, red_d, yellow_d, green_d};
  wire [10:0] cmask = {11{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [10:0] rm, dm;
  task do_check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        rm = rv | ~cmask; dm = dv | ~cmask;
        if (rm !== (rm ^ dm ^ rm)) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h mask=%h", $time, rv, dv, cmask);
        end
      end
    end
  endtask
  always @(posedge clk) begin
    #1 do_check;
    #2 do_check;
    #3 do_check;
    #3 do_check;
  end
  function integer best_err(input integer dummy);
    integer b, q;
    begin
      b = errors;
      for (q = 0; q < 0; q = q + 1) if (erra[q] < b) b = erra[q];
      best_err = b;
    end
  endfunction
  task cyc; begin @(posedge clk); #2; end endtask
  task ncyc(input integer n); begin repeat (n) cyc; end endtask
  initial begin

    integer i, k, r, g;
    ncyc(3); rst_n = 1;
    ncyc(160);                                   // two full cycles without requests
    // requests at every position of the cycle (single-cycle pulses)
    for (k = 0; k < 85; k = k + 1) begin
      pass_request = 1; cyc; pass_request = 0;
      ncyc(k % 3 == 0 ? 1 : 0);
      ncyc(2 + (k * 7) % 5);
    end
    ncyc(100);
    // a request held for many cycles
    pass_request = 1; ncyc(90); pass_request = 0; ncyc(100);
    // random
    for (i = 0; i < 6000; i = i + 1) begin
      r = $urandom % 100;
      pass_request = (r < 3) || (r < 25 && pass_request);
      g = $urandom % 700;
      if (g == 0) begin cyc; rst_n = 0; cyc; rst_n = 1; end
      else if (g == 1) begin cyc; rst_n = 0; #2; rst_n = 1; #1; end
      else if (g == 2) begin cyc; rst_n = 0; ncyc(2 + $urandom % 4); rst_n = 1; end
      else cyc;
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
