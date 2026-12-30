`timescale 1ps/1ps
module tb;
  logic clk=0,reset_n,inputReady;wire readM,rreadM;wire[15:0]address,raddress,num_inst,rnum_inst,output_port,routput_port;
  wire[15:0]data,rdata;logic[15:0]memory[0:65535];logic[15:0]read_value_ref,read_value_dut;
  integer errors=0,samples=0,k;reg[15:0]lfsr=16'h1ace;
  always #5 clk=~clk;
  RefModule refm(readM,address,data,inputReady,reset_n,clk,num_inst,output_port);
  TopModule dut(.readM(rreadM),.address(raddress),.data(rdata),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(rnum_inst),.output_port(routput_port));
  always_comb begin read_value_ref=memory[address];read_value_dut=memory[raddress];end
  assign data=(inputReady&&readM)?read_value_ref:16'bz;
  assign rdata=(inputReady&&rreadM)?read_value_dut:16'bz;
  always@(posedge clk)if(reset_n&&inputReady&&!readM&&data!==16'bz)memory[address]<=data;
  always@(posedge clk or negedge clk or negedge reset_n)begin#1;samples=samples+1;
    if({readM,address,num_inst,output_port,data}!=={rreadM,raddress,rnum_inst,routput_port,rdata})errors=errors+1;
  end
  function[15:0]R(input[1:0]rs,rt,rd,input[5:0]fn);R={4'hf,rs,rt,rd,fn};endfunction
  function[15:0]I(input[3:0]op,input[1:0]rs,rt,input[7:0]imm);I={op,rs,rt,imm};endfunction
  function[15:0]J(input[3:0]op,input[11:0]target);J={op,target};endfunction
  initial begin
    for(k=0;k<65536;k=k+1)memory[k]=0;
    memory[0]=I(4,0,1,5);memory[1]=I(4,0,2,3);memory[2]=R(1,2,3,0);memory[3]=R(1,2,0,1);
    memory[4]=R(1,2,0,2);memory[5]=R(1,2,0,3);memory[6]=R(1,0,0,4);memory[7]=R(1,0,0,5);
    memory[8]=R(1,0,2,6);memory[9]=R(2,0,0,7);memory[10]=I(5,1,0,8'h40);memory[11]=I(6,0,2,8'hab);
    memory[12]=R(3,0,0,28);memory[13]=I(4,0,0,20);memory[14]=I(8,0,3,2);memory[15]=I(7,0,1,2);
    memory[16]=R(1,0,0,28);memory[17]=R(0,0,2,27);memory[18]=R(2,0,0,28);
    memory[19]=I(1,1,3,1);memory[20]=R(0,0,0,28);memory[21]=I(0,1,2,1);memory[22]=R(0,0,0,28);
    memory[23]=I(2,1,0,1);memory[24]=R(0,0,0,28);memory[25]=I(3,1,0,1);memory[26]=I(4,0,0,0);
    memory[27]=J(9,29);memory[28]=R(0,0,0,28);memory[29]=J(10,31);memory[30]=R(0,0,0,28);
    memory[31]=I(4,0,1,40);memory[32]=R(1,0,2,26);memory[33]=R(0,0,0,28);
    memory[34]=R(0,0,0,30);memory[35]=R(0,0,0,31);memory[36]=R(0,0,0,29);memory[40]=R(1,0,0,25);
    reset_n=0;inputReady=0;#17;reset_n=1;
    for(k=0;k<2500;k=k+1)begin@(negedge clk);lfsr={lfsr[14:0],lfsr[15]^lfsr[13]^lfsr[12]^lfsr[10]};inputReady=lfsr[0]|lfsr[3];end
    $finish;
  end
  initial begin#200000;$display("TIMEOUT");$finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
