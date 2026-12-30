`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg reset_n,inputReady;tri[15:0]data,ref_data;
  wire readM,rreadM;wire[15:0]address,raddress,num_inst,rnum_inst;wire[15:0]output_port,routput_port;
  reg[15:0]mem[0:255];integer errors=0,samples=0,i;
  RefModule refdut(.readM(rreadM),.address(raddress),.data(ref_data),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(rnum_inst),.output_port(routput_port));TopModule dut(.*);
  assign data=(inputReady&&readM)?mem[address[7:0]]:16'bz;
  assign ref_data=(inputReady&&rreadM)?mem[raddress[7:0]]:16'bz;
  function[15:0]R(input[1:0]rs,input[1:0]rt,input[1:0]rd,input[5:0]fn);R={4'hf,rs,rt,rd,fn};endfunction
  function[15:0]I(input[3:0]op,input[1:0]rs,input[1:0]rt,input[7:0]imm);I={op,rs,rt,imm};endfunction
  always@(posedge clk)if(reset_n&&inputReady&&!rreadM&&ref_data!==16'bz)mem[raddress[7:0]]<=ref_data;
  task check;begin #1;samples=samples+1;if({readM,address,num_inst,output_port,data}!=={rreadM,raddress,rnum_inst,routput_port,ref_data})errors=errors+1;end endtask
  task tick;begin @(posedge clk);check;@(negedge clk);check;end endtask
  initial begin
    for(i=0;i<256;i=i+1)mem[i]=0;
    mem[0]=I(6,0,1,8'h12);mem[1]=I(4,1,1,8'h34);mem[2]=I(6,0,2,8'hab);mem[3]=I(5,2,2,8'hcd);
    mem[4]=R(1,2,3,0);mem[5]=R(3,1,2,1);mem[6]=R(3,0,0,28);mem[7]=I(8,0,3,40);mem[8]=I(7,0,2,40);mem[9]=R(2,0,0,28);
    mem[10]=I(0,0,0,1);mem[11]=I(1,0,0,1);mem[12]=I(6,0,0,8'hde);mem[13]={4'd9,12'd15};mem[14]=I(6,0,0,8'had);
    mem[15]={4'd10,12'd18};mem[16]=I(6,0,0,8'hba);mem[17]=I(6,0,0,8'hd0);mem[18]=I(4,3,1,1);mem[19]=R(1,0,0,25);
    reset_n=0;inputReady=0;#2;check;tick;reset_n=1;
    for(i=0;i<1800;i=i+1)begin inputReady=($urandom_range(0,3)!=0);tick;end
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
