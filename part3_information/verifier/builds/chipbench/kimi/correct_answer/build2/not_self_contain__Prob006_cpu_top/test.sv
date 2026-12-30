`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg reset_n=0,inputReady=0;
 wire readM,rreadM;wire[15:0]address,raddress,num_inst,rnum_inst;wire[15:0]output_port,routput_port;
 tri[15:0]data,rdata;reg[15:0]mem[0:255],rmem[0:255];integer errors=0,samples=0,i;
 assign data=readM?mem[address[7:0]]:16'bz;assign rdata=rreadM?rmem[raddress[7:0]]:16'bz;
 RefModule refm(.readM(rreadM),.address(raddress),.data(rdata),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(rnum_inst),.output_port(routput_port));
 TopModule dut(.readM(readM),.address(address),.data(data),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(num_inst),.output_port(output_port));
 always@(posedge clk)begin if(!readM&&data!==16'bz)mem[address[7:0]]<=data;if(!rreadM&&rdata!==16'bz)rmem[raddress[7:0]]<=rdata;end
 always@(negedge clk)begin samples=samples+1;if({readM,address,num_inst,output_port,data}!=={rreadM,raddress,rnum_inst,routput_port,rdata})errors=errors+1;end
 function[15:0]R(input[1:0]rs,input[1:0]rt,input[1:0]rd,input[5:0]fn);R={4'hf,rs,rt,rd,fn};endfunction
 function[15:0]I(input[3:0]op,input[1:0]rs,input[1:0]rt,input[7:0]imm);I={op,rs,rt,imm};endfunction
 initial begin
  for(i=0;i<256;i=i+1)begin mem[i]=R(0,0,0,29);rmem[i]=R(0,0,0,29);end
  mem[0]=I(6,0,1,8'h12);mem[1]=I(4,1,1,8'h34);mem[2]=I(6,0,2,0);mem[3]=I(4,2,2,5);
  mem[4]=R(1,2,3,0);mem[5]=R(3,0,0,28);mem[6]=I(8,2,3,0);mem[7]=I(7,2,2,0);
  mem[8]=R(2,1,3,1);mem[9]=R(3,0,0,28);mem[10]=I(1,1,1,2);mem[11]=I(6,0,3,8'hff);
  mem[12]=I(0,1,2,1);mem[13]=R(0,0,0,29);mem[14]=I(2,3,0,1);mem[15]=R(0,0,0,29);
  mem[16]=I(3,3,0,1);mem[17]=I(10,0,0,20);mem[18]=R(3,0,0,28);mem[19]=R(0,0,0,29);
  mem[20]=I(4,0,0,8'hfe);mem[21]=R(0,0,1,7);mem[22]=R(1,0,2,5);mem[23]=R(2,0,3,4);
  mem[24]=I(4,2,2,25);mem[25]=R(2,0,0,26);mem[26]=R(0,0,0,28);mem[27]=I(4,0,2,3);
  mem[28]=R(2,0,0,25);mem[29]=I(5,0,0,8'h0f);mem[30]=R(0,0,1,6);mem[31]=R(1,0,2,2);
  mem[32]=R(1,2,3,3);mem[33]=R(3,0,0,28);mem[34]=R(0,0,0,30);mem[35]=R(0,0,0,31);mem[36]=R(0,0,0,29);
  for(i=0;i<=36;i=i+1)rmem[i]=mem[i];
  repeat(2)@(posedge clk);@(posedge clk);reset_n<=1;inputReady<=1;
  repeat(500)begin@(posedge clk);inputReady<=$urandom_range(0,7)!=0;end
  @(posedge clk);reset_n<=0;inputReady<=0;repeat(2)@(posedge clk);reset_n<=1;inputReady<=1;
  repeat(500)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#30000;$display("TIMEOUT");$finish;end
endmodule
