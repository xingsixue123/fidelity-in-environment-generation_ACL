`timescale 1ns/1ps
module tb;
  reg  clk;
  reg  rst_n;
  reg [7:0] data_in;
  reg  valid_a;
  reg  ready_b;
  wire  ref_ready_a, dut_ready_a;
  wire  ref_valid_b, dut_valid_b;
  wire [9:0] ref_data_out, dut_data_out;
  RefModule ref_u (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ref_ready_a), .valid_b(ref_valid_b), .data_out(ref_data_out));
  TopModule dut_u (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(dut_ready_a), .valid_b(dut_valid_b), .data_out(dut_data_out));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_ready_a !== dut_ready_a) || (ref_valid_b !== dut_valid_b) || (ref_data_out !== dut_data_out)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial begin clk=0; forever #5 clk=~clk; end
  initial data_in=0;
  initial valid_a=0;
  initial ready_b=0;
  always @(posedge clk) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    rst_n=0;
    #2;
    repeat (2) @(posedge clk); #1; testing=1;
    repeat (3) @(negedge clk);
    rst_n=1;
    for (i=0;i<700;i=i+1) begin
      @(negedge clk);
      data_in=$urandom;
      valid_a=($urandom%4!=0);
      ready_b=$urandom;
      if(i==350) rst_n=0; if(i==353) rst_n=1;
      #1; check;
    end
    repeat (5) @(negedge clk);
    completed=1;
    $finish;
  end
endmodule
