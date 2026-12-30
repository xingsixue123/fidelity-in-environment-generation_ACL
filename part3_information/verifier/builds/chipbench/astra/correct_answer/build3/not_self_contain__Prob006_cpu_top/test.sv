`timescale 1ns/1ps
module tb;

integer errors=0, samples=0;
integer i,j,k;
reg [31:0] random_state=32'h91e10da5;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
function [31:0] edge32(input integer n);
 begin case(n)
 0:edge32=0; 1:edge32=1; 2:edge32=32'hffffffff; 3:edge32=32'h80000000;
 4:edge32=32'h7fffffff; 5:edge32=32'h80000001; 6:edge32=32'hfffffffe;
 7:edge32=31; 8:edge32=32; 9:edge32=33; 10:edge32=32'haaaaaaaa; default:edge32=32'h55555555;
 endcase end
endfunction
reg inputReady=0;
reg reset_n=0;
reg clk=0;
wire readM_ref, readM_dut;
wire [16-1:0] address_ref, address_dut;
wire [16-1:0] num_inst_ref, num_inst_dut;
wire [16-1:0] output_port_ref, output_port_dut;

tri [15:0] data_ref,data_dut;
reg memory_drives=0;
reg [15:0] memory_value=0;
reg [15:0] memory[0:65535];
assign data_ref=memory_drives?memory_value:16'bz;
assign data_dut=memory_drives?memory_value:16'bz;
RefModule  reference(.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.readM(readM_ref),.address(address_ref),.num_inst(num_inst_ref),.output_port(output_port_ref),.data(data_ref));
TopModule  dut(.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.readM(readM_dut),.address(address_dut),.num_inst(num_inst_dut),.output_port(output_port_dut),.data(data_dut));
task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(readM_ref) === 1'bx) || (readM_dut !== readM_ref))) begin bad=1; if(errors<8) $display("t=%0t readM: got=%h expected=%h",$time,readM_dut,readM_ref); end
if((1) && ((^(address_ref) === 1'bx) || (address_dut !== address_ref))) begin bad=1; if(errors<8) $display("t=%0t address: got=%h expected=%h",$time,address_dut,address_ref); end
if((1) && ((^(num_inst_ref) === 1'bx) || (num_inst_dut !== num_inst_ref))) begin bad=1; if(errors<8) $display("t=%0t num_inst: got=%h expected=%h",$time,num_inst_dut,num_inst_ref); end
if((1) && ((output_port_dut !== output_port_ref))) begin bad=1; if(errors<8) $display("t=%0t output_port: got=%h expected=%h",$time,output_port_dut,output_port_ref); end

if(data_ref!==data_dut) begin bad=1; if(errors<8) $display("t=%0t bus got=%h expected=%h",$time,data_dut,data_ref); end
if(bad) errors=errors+1; end endtask

task tick; begin #2; check; clk=1; #1; check; #2; clk=0; #1; check; end endtask
task reset_dut;
 begin reset_n=0; memory_drives=0; inputReady=0; #1; check; tick; reset_n=1; #1; check; end
endtask
function [15:0] imm_inst(input [3:0] op,input [1:0] rs,rt,input [7:0] imm);
 imm_inst={op,rs,rt,imm};
endfunction
function [15:0] reg_inst(input [1:0] rs,rt,rd,input [5:0] fn);
 reg_inst={4'hf,rs,rt,rd,fn};
endfunction
task execute(input [15:0] instruction,input integer wait_cycles);
 integer t;
 begin
 memory_drives=1; memory_value=instruction; inputReady=0;
 for(t=0;t<wait_cycles;t=t+1) tick;
 inputReady=1; tick;
 inputReady=0; memory_drives=0;
 if(instruction[15:12]==7 || instruction[15:12]==8) begin
  tick;
  if(instruction[15:12]==7) begin memory_drives=1; memory_value=memory[address_ref]; end
  for(t=0;t<wait_cycles+1;t=t+1) tick;
  if(instruction[15:12]==8) memory[address_ref]=data_ref;
  inputReady=1; tick; memory_drives=0; inputReady=0;
 end else tick;
 end
endtask
task observe_registers;
 integer r;
 begin for(r=0;r<4;r=r+1) execute(reg_inst(r,0,0,28),r%2); end
endtask
reg [15:0] instruction;
reg [1:0] ra,rb,rd;
reg [7:0] off;
initial begin
 for(i=0;i<65536;i=i+1) memory[i]=(i*73)^16'hb6e3;
 reset_n=1; #1; reset_dut; observe_registers;
 for(i=0;i<4;i=i+1) begin
  execute(imm_inst(6,0,i,8'h80+i),i);
  execute(imm_inst(4,i,i,8'h91+i),i);
 end
 observe_registers;
 for(i=0;i<8;i=i+1) for(j=0;j<4;j=j+1) begin
  execute(reg_inst(j,(j+1)%4,(j+2)%4,i),i%4); observe_registers;
 end
 for(i=0;i<256;i=i+1) begin
  execute(imm_inst(4,i%4,(i+1)%4,i),i%3);
  execute(imm_inst(5,(i+1)%4,(i+2)%4,i),i%2);
  if(i%16==0) observe_registers;
 end
 // Branch offsets are relative to the current PC, including negative offsets.
 for(i=0;i<16;i=i+1) begin
  execute(imm_inst(6,0,0,0),0);
  execute(imm_inst(4,0,1,1),0);
  execute(imm_inst(0,0,1,(i*23)),2);
  execute(imm_inst(0,0,0,(i*23)),1);
  execute(imm_inst(1,1,1,(i*23)),0);
  execute(imm_inst(1,0,1,(i*23)),2);
  execute(imm_inst(2,1,0,(i*23)),1);
  execute(imm_inst(2,0,0,(i*23)),0);
  execute(imm_inst(3,1,0,(i*23)),0);
  execute(imm_inst(3,0,0,(i*23)),1);
 end
 for(i=0;i<160;i=i+1) begin
  ra=rnd(); rb=rnd(); off=rnd();
  execute(imm_inst(8,ra,rb,off),i%4);
  execute(imm_inst(7,ra,(rb+1)%4,off),i%5);
  observe_registers;
 end
 execute(imm_inst(6,0,0,8'ha0),1);
 execute(imm_inst(4,0,0,8'h64),1);
 execute(reg_inst(0,0,0,25),1);
 execute(16'h9123,2);
 execute(16'haabc,3); observe_registers;
 execute(reg_inst(3,0,3,26),2); observe_registers;
 execute(reg_inst(0,0,0,30),1);
 execute(reg_inst(0,0,0,31),1); observe_registers;
 for(i=0;i<400;i=i+1) begin
  ra=rnd(); rb=rnd(); rd=rnd(); off=rnd();
  case(i%11)
   0,1,2:execute(reg_inst(ra,rb,rd,rnd()%8),i%4);
   3:execute({4'h9,i[11:0]},i%3);
   4:execute({4'ha,i[11:0]},i%3);
   5:execute(reg_inst(ra,rb,rd,25),i%3);
   6:execute(reg_inst(ra,rb,rd,26),i%3);
   7:execute(imm_inst(6,ra,rd,off),i%3);
   8:execute(imm_inst(4,ra,rd,off),i%3);
   9:execute(imm_inst(5,ra,rd,off),i%3);
   10:execute(imm_inst(7,ra,rd,off),i%3);
  endcase
  observe_registers;
 end
 // Reset abandons a captured instruction before writeback.
 memory_drives=1; memory_value=imm_inst(6,0,2,8'hff); inputReady=1; tick;
 reset_dut; observe_registers;
 execute(imm_inst(6,0,0,8'h12),1);
 execute(reg_inst(0,0,0,29),2);
 memory_drives=1; memory_value=16'hffff; inputReady=1; repeat(12) tick;
 reset_dut; observe_registers;
 #2; $finish;
end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
