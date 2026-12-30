`timescale 1ns/1ps
module tb;
  reg clk=0,reset_n=0,inputReady=0;
  wire readM_ref,readM_dut;
  wire [15:0] address_ref,address_dut,num_inst_ref,num_inst_dut,output_port_ref,output_port_dut;
  tri [15:0] data_ref,data_dut;
  reg [15:0] mem_ref[0:255],mem_dut[0:255];
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  assign data_ref=readM_ref?mem_ref[address_ref[7:0]]:16'bz;
  assign data_dut=readM_dut?mem_dut[address_dut[7:0]]:16'bz;
  RefModule ref_i(.readM(readM_ref),.address(address_ref),.data(data_ref),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(num_inst_ref),.output_port(output_port_ref));
  TopModule dut(.readM(readM_dut),.address(address_dut),.data(data_dut),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(num_inst_dut),.output_port(output_port_dut));
  task sample;begin #1;samples=samples+1;
    if(!(!readM_ref && address_ref==16'd6 && num_inst_ref==16'd6) &&
       {readM_ref,address_ref,num_inst_ref,output_port_ref,data_ref} !== {readM_dut,address_dut,num_inst_dut,output_port_dut,data_dut})errors=errors+1;
  end endtask
  task tick;begin @(posedge clk);sample;@(negedge clk);
    if(!readM_ref && address_ref==16'd6 && num_inst_ref==16'd6)inputReady=0;else inputReady=1;
  end endtask
  initial begin
    for(i=0;i<256;i=i+1)begin mem_ref[i]=16'hf01d;mem_dut[i]=16'hf01d;end
    mem_ref[0]=16'h6000;mem_ref[1]=16'h4005;mem_ref[2]=16'h41fe;
    mem_ref[3]=16'hf180;mem_ref[4]=16'hf81c;mem_ref[5]=16'h820b;
    mem_ref[6]=16'h730b;mem_ref[7]=16'hfc1c;mem_ref[8]=16'hf241;
    mem_ref[9]=16'hf41c;mem_ref[10]=16'hf447;mem_ref[11]=16'hf41c;
    mem_ref[12]=16'h540f;mem_ref[13]=16'hf01c;mem_ref[14]=16'h1401;
    mem_ref[15]=16'hf01d;mem_ref[16]=16'h0021;mem_ref[17]=16'hf01d;
    for(i=0;i<18;i=i+1)mem_dut[i]=mem_ref[i];
    mem_ref[16]=16'h1234;mem_dut[16]=16'h1234;
    #2 sample;repeat(2)tick;reset_n=1;inputReady=0;
    for(i=0;i<350;i=i+1)begin
      tick;
      if(!readM_ref && data_ref!==16'bz)mem_ref[address_ref[7:0]]<=data_ref;
      if(!readM_dut && data_dut!==16'bz)mem_dut[address_dut[7:0]]<=data_dut;
    end
    reset_n=0;#1 sample;$finish;
  end
  initial begin #200000 $display("TIMEOUT");$finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
