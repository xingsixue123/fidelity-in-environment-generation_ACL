`timescale 1ps/1ps
module tb;
  reg clk=0,reset_n,inputReady=1;
  tri [15:0] data_bus;
  logic readM_ref,readM_dut; logic [15:0] addr_ref,addr_dut,num_ref,num_dut,out_ref,out_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.readM(readM_ref),.address(addr_ref),.data(data_bus),.inputReady,.reset_n,.clk,.num_inst(num_ref),.output_port(out_ref));
  TopModule dut(.readM(readM_dut),.address(addr_dut),.data(data_bus),.inputReady,.reset_n,.clk,.num_inst(num_dut),.output_port(out_dut));
  Ref_Memory memory(.r_readM(readM_ref),.r_address(addr_ref),.d_readM(readM_dut),.d_address(addr_dut),.data(data_bus));
  always @(posedge clk) begin #1; samples++;
    if(readM_dut!==readM_ref||addr_dut!==addr_ref||num_dut!==num_ref||out_dut!==out_ref) errors++;
  end
  initial begin
    reset_n=0; #7; reset_n=1;
    for(i=0;i<80;i++) begin
      @(negedge clk);
      if(i==45) begin reset_n=0; #1; reset_n=1; end
    end
    #10 $finish;
  end
  initial begin #10000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

module Ref_Memory(input r_readM,input [15:0] r_address,input d_readM,input [15:0] d_address,inout tri [15:0] data);
  logic [15:0] mem[0:15];
  initial begin
    mem[0]=16'h4405; mem[1]=16'h6212; mem[2]=16'h5334; mem[3]=16'hF040;
    mem[4]=16'hF241; mem[5]=16'hF033; mem[6]=16'hF800; mem[7]=16'h1002;
    mem[8]=16'h4F01; mem[9]=16'h9000;
  end
  assign data=(r_readM)?mem[r_address[7:0]]:(d_readM)?mem[d_address[7:0]]:16'bz;
endmodule
