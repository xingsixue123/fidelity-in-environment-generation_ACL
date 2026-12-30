`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg [7:0] in_A;
  reg [7:0] in_B;
  reg [1:0] in_operation;
  wire [7:0] ref_out_c, dut_out_c;
  RefModule ref_inst (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(ref_out_c));
  TopModule dut_inst (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(dut_out_c));
  task check;
    begin
      samples=samples+1;
      if ({ref_out_c} !== {dut_out_c}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial in_A=0;
  initial in_B=0;
  initial in_operation=0;
  initial begin
    #2;
    repeat (800) begin
      #5;
      in_A=$urandom;
      in_B=$urandom;
      in_operation=$urandom;
      #1; check;
    end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
