`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n,valid_a,ready_b; reg [7:0] data_in; logic ra_ref,ra_dut,vb_ref,vb_dut; logic [9:0] do_ref,do_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.data_in,.valid_a,.ready_b,.ready_a(ra_ref),.valid_b(vb_ref),.data_out(do_ref));
  TopModule dut(.clk,.rst_n,.data_in,.valid_a,.ready_b,.ready_a(ra_dut),.valid_b(vb_dut),.data_out(do_dut));
  always @(posedge clk) begin #1; samples++; if(ra_dut!==ra_ref||vb_dut!==vb_ref||do_dut!==do_ref) errors++; end
  initial begin rst_n=0;data_in=0;valid_a=0;ready_b=0;#3;samples++;if(ra_dut!==ra_ref||vb_dut!==vb_ref||do_dut!==do_ref)errors++;@(negedge clk);rst_n=1;
    for(i=0;i<1000;i++) begin @(negedge clk); data_in=$urandom&255; valid_a=($urandom%3)!=0; ready_b=($urandom%4)!=0; end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
