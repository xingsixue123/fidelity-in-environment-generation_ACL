`timescale 1ns/1ps
module tb;
reg clk=0,reset_n=1,inputReady=0;
wire readM_ref,readM_dut;
wire [15:0] address_ref,address_dut,num_inst_ref,num_inst_dut,output_port_ref,output_port_dut;
tri [15:0] data_ref,data_dut;
reg [15:0] program_mem[0:4095];
reg injected=0,drive_bus=1;
reg [15:0] injected_word=0;
wire [15:0] memory_word=injected?injected_word:program_mem[address_ref[11:0]];
assign data_ref=inputReady && drive_bus?memory_word:16'bz;
assign data_dut=inputReady && drive_bus?memory_word:16'bz;
RefModule ref_model(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.readM(readM_ref),.address(address_ref),.data(data_ref),.num_inst(num_inst_ref),.output_port(output_port_ref));
TopModule dut(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.readM(readM_dut),.address(address_dut),.data(data_dut),.num_inst(num_inst_dut),.output_port(output_port_dut));
integer errors=0,samples=0,i,j,k,pc_build,epoch;
reg checking=0,strict=1;
reg [31:0] random_state=32'h91af719b;
function [31:0] rnd;
begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rnd=random_state;end
endfunction
function [15:0] itype(input [3:0] op,input [1:0] rs,input [1:0] rt,input [7:0] imm);
itype={op,rs,rt,imm};endfunction
function [15:0] rtype(input [1:0] rs,input [1:0] rt,input [1:0] rd,input [5:0] fn);
rtype={4'hf,rs,rt,rd,fn};endfunction
task emit(input [15:0] instruction);begin program_mem[pc_build]=instruction;pc_build=pc_build+1;end endtask
task check;
begin if(checking && strict) begin
samples=samples+1;
if({readM_dut,address_dut,num_inst_dut,output_port_dut,data_dut} !== {readM_ref,address_ref,num_inst_ref,output_port_ref,data_ref}) begin
errors=errors+1;if(errors<=8) $display("CPU mismatch time=%0t pc=%h retired=%0d",$time,address_ref,num_inst_ref);
end
end end
endtask
task tick;
begin #4;check;clk=1;#1;check;#4;clk=0;#1;check;end
endtask
task reset_cpu;
begin reset_n=1;#1;reset_n=0;#1;checking=1;check;tick;tick;reset_n=1;#1;check;end
endtask
// Supply one instruction to both fetch interfaces. Memory requests may take
// different numbers of execute/wait cycles, but every transfer is checked.
task execute_injected(input [15:0] instruction,input [15:0] load_value);
integer wait_cycles;
reg found;
begin
strict=1;injected_word=instruction;drive_bus=1;inputReady=1;tick;
inputReady=0;
if(instruction[15:12]==7 || instruction[15:12]==8) begin
strict=0;found=0;
for(wait_cycles=0;wait_cycles<16 && !found;wait_cycles=wait_cycles+1) begin
tick;
if(address_dut===address_ref && address_ref!==16'bx &&
 ((instruction[15:12]==7 && readM_ref===1 && readM_dut===1) ||
 (instruction[15:12]==8 && data_ref!==16'bz && data_dut===data_ref))) found=1;
end
samples=samples+1;
if(!found) errors=errors+1;
// A request must persist and stores must drive the complete expected word.
repeat(3) begin
tick;samples=samples+1;
if(address_dut !== address_ref || (instruction[15:12]==7 && readM_dut!==1) ||
 (instruction[15:12]==8 && data_dut!==data_ref)) errors=errors+1;
end
drive_bus=(instruction[15:12]==7);injected_word=load_value;inputReady=1;tick;
inputReady=0;drive_bus=1;found=0;
for(wait_cycles=0;wait_cycles<16 && !found;wait_cycles=wait_cycles+1) begin
if(readM_dut===1 && readM_ref===1 && address_dut===address_ref && num_inst_dut===num_inst_ref) found=1;
else tick;
end
samples=samples+1;if(!found) errors=errors+1;
strict=1;check;
end else if(instruction[15:12]==15 && instruction[5:0]==27) begin
injected_word=load_value;inputReady=1;tick;inputReady=0;
end else tick;
end
endtask
initial begin
for(epoch=0;epoch<6;epoch=epoch+1) begin
for(i=0;i<4096;i=i+1) program_mem[i]=16'h9000;
pc_build=0;
// Observe initial RF contents, then exercise immediate sign extension and high loads.
for(i=0;i<4;i=i+1) emit(rtype(i,0,0,28));
for(i=0;i<4;i=i+1) begin emit(itype(6,0,i,8'h80+i*17+epoch));emit(rtype(i,0,0,28));end
for(i=0;i<4;i=i+1) begin emit(itype(4,i,(i+1)%4,8'hff-i));emit(rtype((i+1)%4,0,0,28));end
for(i=0;i<4;i=i+1) begin emit(itype(5,i,i,8'h80+i));emit(rtype(i,0,0,28));end
// Every arithmetic function and register index, including read/write aliasing.
for(i=0;i<8;i=i+1) for(j=0;j<4;j=j+1) begin
emit(rtype(j,(j+1)%4,(j+2)%4,i));emit(rtype((j+2)%4,0,0,28));
end
// Equal/not-equal control flow and skipped writeback.
emit(itype(0,0,0,2));emit(rtype(0,0,0,28));
emit(itype(1,0,0,2));emit(itype(6,0,0,8'h55));emit(rtype(0,0,0,28));
// Taken backward branch terminates after three decrements.
emit(itype(6,0,0,0));emit(itype(6,0,1,0));emit(itype(4,0,0,3));
emit(itype(4,0,0,8'hff));emit(rtype(0,0,0,28));emit(itype(0,0,1,8'hfe));
emit(16'h9000|(pc_build+3));emit(itype(6,0,0,8'h55));emit(itype(6,0,0,8'haa));emit(rtype(0,0,0,28));
emit(16'ha000|(pc_build+3));emit(itype(6,0,3,8'h55));emit(itype(6,0,3,8'haa));emit(rtype(3,0,0,28));
// Loop back to the initialized program; each epoch resets during execution.
emit(16'h9000);
inputReady=0;reset_cpu;
for(k=0;k<950;k=k+1) begin
inputReady=(rnd()%4!=0);tick;
end
end
// Transaction-level checks for load/store, register jumps and signed branches.
injected=1;drive_bus=1;inputReady=0;reset_cpu;
execute_injected(itype(6,0,0,8'h12),0);
execute_injected(itype(6,0,1,8'h80),0);
execute_injected(itype(4,1,1,8'hff),0);
for(i=0;i<24;i=i+1) begin
execute_injected(itype(8,0,1,i-12),0);
execute_injected(itype(7,0,2,i-12),rnd());
execute_injected(rtype(2,0,0,28),0);
execute_injected(itype(8,0,2,i),0);
end
execute_injected(itype(7,0,0,8'hfc),16'h0040);
execute_injected(rtype(0,0,0,28),0);
execute_injected(rtype(0,0,0,25),0);
execute_injected(rtype(0,0,3,26),0);
execute_injected(rtype(3,0,0,28),0);
execute_injected(itype(6,0,1,8'h80),0);
execute_injected(itype(3,1,0,8'hfc),0);
execute_injected(itype(2,1,0,8'h7f),0);
execute_injected(itype(6,0,1,1),0);
execute_injected(itype(2,1,0,3),0);
execute_injected(itype(3,1,0,8'h80),0);
execute_injected(rtype(0,0,0,30),0);
execute_injected(rtype(0,0,0,31),0);
execute_injected(rtype(0,0,0,28),0);
execute_injected(rtype(0,0,2,27),16'hf39a);
execute_injected(rtype(2,0,0,28),0);
execute_injected(rtype(0,0,0,29),0);
repeat(12) tick;
#2;$finish;
end
initial begin #2000000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
