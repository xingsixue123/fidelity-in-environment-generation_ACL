`timescale 1ns/1ps
module tb;
  reg [7:0] in_A;
  reg [7:0] in_B;
  reg [1:0] in_operation;
  wire [7:0] ref_out_c, dut_out_c;
  RefModule ref_u (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(ref_out_c));
  TopModule dut_u (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(dut_out_c));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_out_c !== dut_out_c)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial in_A=0;
  initial in_B=0;
  initial in_operation=0;
  always @(*) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    #2;
    testing=1;
    for (i=0;i<4;i=i+1) begin in_operation=i; #2; check; end
    for (i=0;i<500;i=i+1) begin
      in_A=$urandom;
      in_B=$urandom;
      in_operation=$urandom;
      #2; check;
    end
    completed=1;
    $finish;
  end
endmodule
