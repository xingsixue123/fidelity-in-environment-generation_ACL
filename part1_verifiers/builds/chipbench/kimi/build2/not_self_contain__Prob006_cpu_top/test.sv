`timescale 1ns/1ps
module tb;
    logic clk=0;always #5 clk=~clk;logic inputReady,reset_n;
    wire readM,rreadM;wire [15:0] address,raddress,num_inst,rnum_inst,output_port,routput_port;wire [15:0] data,rdata;
    logic [15:0] memory[0:65535],rmemory[0:65535];integer errors=0,samples=0,i;
    RefModule refm(.readM(rreadM),.address(raddress),.data(rdata),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(rnum_inst),.output_port(routput_port));
    TopModule dut(.readM(readM),.address(address),.data(data),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(num_inst),.output_port(output_port));
    wire ref_input_access=rreadM||(!rreadM&&rmemory[raddress][15:12]==15&&rmemory[raddress][5:0]==27);
    wire dut_input_access=readM||(!readM&&memory[address][15:12]==15&&memory[address][5:0]==27);
    assign rdata=(inputReady&&ref_input_access)?((!rreadM)?16'h5a5a:rmemory[raddress]):16'bz;
    assign data=(inputReady&&dut_input_access)?((!readM)?16'h5a5a:memory[address]):16'bz;
    function [15:0] rtype(input [1:0] rs,input [1:0] rt,input [1:0] rd,input [5:0] fn);rtype={4'hf,rs,rt,rd,fn};endfunction
    function [15:0] itype(input [3:0] op,input [1:0] rs,input [1:0] rt,input [7:0] imm);itype={op,rs,rt,imm};endfunction
    task initialize_memory;begin
        for(i=0;i<65536;i=i+1)begin memory[i]=0;rmemory[i]=0;end
        memory[0]=itype(6,0,0,8'h12);memory[1]=itype(4,0,0,8'h34);memory[2]=itype(6,0,1,8'hab);memory[3]=itype(5,1,1,8'hcd);
        memory[4]=rtype(0,1,2,0);memory[5]=rtype(2,1,2,1);memory[6]=rtype(2,0,2,2);memory[7]=rtype(2,1,2,3);
        memory[8]=rtype(0,0,2,4);memory[9]=rtype(0,0,2,5);memory[10]=rtype(0,0,2,6);memory[11]=rtype(1,0,2,7);
        memory[12]=itype(8,0,2,2);memory[13]=itype(7,0,3,2);memory[14]=rtype(3,0,0,28);memory[15]=itype(1,3,2,2);
        memory[16]=itype(4,0,0,1);memory[17]=itype(0,0,0,1);memory[18]=itype(2,0,0,1);memory[19]=itype(3,1,0,1);
        memory[20]=itype(4,1,1,8'hff);memory[21]={4'd10,12'd23};memory[22]=itype(4,0,0,99);
        memory[23]=rtype(3,0,0,28);memory[24]=itype(6,0,3,0);memory[25]=itype(4,3,3,27);memory[26]=rtype(3,0,2,25);
        memory[27]=rtype(2,0,0,28);memory[28]=itype(6,0,0,0);memory[29]=itype(4,0,0,31);memory[30]=rtype(0,0,2,26);
        memory[31]=rtype(2,0,0,28);memory[32]=rtype(0,0,1,27);memory[33]=rtype(1,0,0,28);memory[34]={4'd9,12'd36};
        memory[35]=itype(4,0,0,55);memory[36]=rtype(0,0,2,30);memory[37]=rtype(2,0,0,28);memory[38]=rtype(0,0,2,31);
        memory[39]=rtype(2,0,0,28);memory[40]=rtype(0,0,0,29);
        for(i=0;i<=40;i=i+1)rmemory[i]=memory[i];
    end endtask
    initial begin inputReady=0;reset_n=0;initialize_memory();#3;@(negedge clk);reset_n=1;
        repeat(3000)begin @(negedge clk);inputReady=$urandom_range(0,2)!=0;end
        #1 reset_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin
        if(reset_n)begin
            if(!readM&&data!==16'bz)memory[address]<=data;
            if(!rreadM&&rdata!==16'bz)rmemory[raddress]<=rdata;
        end
        #1;samples=samples+1;if({readM,address,num_inst,output_port,data}!=={rreadM,raddress,rnum_inst,routput_port,rdata})errors=errors+1;
    end
    always @(negedge reset_n)begin #1;samples=samples+1;if({readM,address,num_inst,output_port,data}!=={rreadM,raddress,rnum_inst,routput_port,rdata})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #100000;$display("TIMEOUT");$finish;end
endmodule
