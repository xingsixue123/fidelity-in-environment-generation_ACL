`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n,valid_in; reg [23:0] data_in; logic v_ref,v_dut; logic [127:0] db_ref,db_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.valid_in,.data_in,.valid_out(v_ref),.data_out(db_ref));
  TopModule dut(.clk,.rst_n,.valid_in,.data_in,.valid_out(v_dut),.data_out(db_dut));
  always @(posedge clk) begin #1; samples++; if(v_dut!==v_ref||db_dut!==db_ref) errors++; end
  initial begin rst_n=0;valid_in=0;data_in=0;#3;samples++;if(v_dut!==v_ref||db_dut!==db_ref)errors++;@(negedge clk);rst_n=1;
    for(i=0;i<400;i++) begin @(negedge clk); valid_in=($urandom%3)!=0; data_in=$urandom&16777215; end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
