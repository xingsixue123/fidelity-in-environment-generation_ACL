`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg pass_request;
  wire [7:0] clock_ref;
  wire [7:0] clock_dut;
  wire red_ref;
  wire red_dut;
  wire yellow_ref;
  wire yellow_dut;
  wire green_ref;
  wire green_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({clock_ref,red_ref,yellow_ref,green_ref} !== {clock_dut,red_dut,yellow_dut,green_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));
  initial begin
    rst_n = 1'b0;
    pass_request = 1'b0;
    pass_request=0; #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<700;i=i+1) begin
      @(negedge clk);
      if (i%173==0) rst_n=0; else begin rst_n=1; pass_request=$urandom; end
      #1 check;
    end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
