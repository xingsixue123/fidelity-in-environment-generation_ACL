`timescale 1ns/1ps
module tb;
  reg [7:0] in_A = 0;
  reg [7:0] in_B = 0;
  reg [1:0] in_operation = 0;
  wire [7:0] out_c_ref, out_c_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h08d12e65;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
  TopModule dut (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (out_c_dut !== out_c_ref)) begin
          bad=1;
          if(errors<8) $display("out_c at %0t: expected %h, got %h", $time, out_c_ref, out_c_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick; begin #2; check(); end endtask

  initial begin
    checking=1;
    for(i=0;i<262144;i=i+1) begin {in_operation,in_A,in_B}=i; tick(); end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
