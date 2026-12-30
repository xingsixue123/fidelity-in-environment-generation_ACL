`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst = '0;
reg we_i = '0;
reg [5-1:0] waddr_i = '0;
reg [5-1:0] raddr_i = '0;
reg [32-1:0] data_i = '0;
reg [32-1:0] excepttype_i = '0;
reg [6-1:0] int_i = '0;
reg [32-1:0] current_inst_addr_i = '0;
reg is_in_delayslot_i = '0;
wire [32-1:0] data_o_ref, data_o_dut;
wire [32-1:0] count_o_ref, count_o_dut;
wire [32-1:0] compare_o_ref, compare_o_dut;
wire [32-1:0] status_o_ref, status_o_dut;
wire [32-1:0] cause_o_ref, cause_o_dut;
wire [32-1:0] epc_o_ref, epc_o_dut;
wire [32-1:0] config_o_ref, config_o_dut;
wire [32-1:0] prid_o_ref, prid_o_dut;
wire timer_int_o_ref, timer_int_o_dut;
RefModule reference (
    .clk(clk),
    .rst(rst),
    .we_i(we_i),
    .waddr_i(waddr_i),
    .raddr_i(raddr_i),
    .data_i(data_i),
    .excepttype_i(excepttype_i),
    .int_i(int_i),
    .current_inst_addr_i(current_inst_addr_i),
    .is_in_delayslot_i(is_in_delayslot_i),
    .data_o(data_o_ref),
    .count_o(count_o_ref),
    .compare_o(compare_o_ref),
    .status_o(status_o_ref),
    .cause_o(cause_o_ref),
    .epc_o(epc_o_ref),
    .config_o(config_o_ref),
    .prid_o(prid_o_ref),
    .timer_int_o(timer_int_o_ref)
);
TopModule candidate (
    .clk(clk),
    .rst(rst),
    .we_i(we_i),
    .waddr_i(waddr_i),
    .raddr_i(raddr_i),
    .data_i(data_i),
    .excepttype_i(excepttype_i),
    .int_i(int_i),
    .current_inst_addr_i(current_inst_addr_i),
    .is_in_delayslot_i(is_in_delayslot_i),
    .data_o(data_o_dut),
    .count_o(count_o_dut),
    .compare_o(compare_o_dut),
    .status_o(status_o_dut),
    .cause_o(cause_o_dut),
    .epc_o(epc_o_dut),
    .config_o(config_o_dut),
    .prid_o(prid_o_dut),
    .timer_int_o(timer_int_o_dut)
);
integer errors=0, samples=0;
reg enabled=0, done=0;
integer i,j,k;
reg [31:0] rng=32'hc0ffee31;
function [31:0] rnd;
    input dummy;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        rnd=rng;
    end
endfunction
// Compare after delta-cycle and nonblocking updates have settled.
task check;
    begin
        if(enabled) begin
            samples=samples+1;
if ({count_o_ref,compare_o_ref,status_o_ref,cause_o_ref,epc_o_ref,config_o_ref,prid_o_ref,timer_int_o_ref} !== {count_o_dut,compare_o_dut,status_o_dut,cause_o_dut,epc_o_dut,config_o_dut,prid_o_dut,timer_int_o_dut}) errors=errors+1;
if((rst || raddr_i==9 || raddr_i==11 || raddr_i==12 || raddr_i==13 || raddr_i==14 || raddr_i==15 || raddr_i==16) && data_o_ref!==data_o_dut) errors=errors+1;
        end
    end
endtask
task tick;
    begin
        #1; check(); #3; clk=1; #1; check();
        #4; clk=0; #1; check();
    end
endtask
task write_reg(input [4:0] a,input [31:0] d);
begin we_i=1; waddr_i=a; data_i=d; excepttype_i=0; raddr_i=a; tick(); we_i=0; tick(); end endtask
initial begin
rst=1; repeat(2) tick(); enabled=1; #1; check(); rst=0;

for(i=0;i<32;i=i+1) begin raddr_i=i; tick(); end
write_reg(9,32'hfffffffc); repeat(6) tick();
write_reg(11,12); write_reg(9,9); repeat(8) tick(); write_reg(11,0); repeat(4) tick();
write_reg(11,20); write_reg(9,20); tick(); write_reg(11,0);
for(k=0;k<2;k=k+1) for(j=0;j<6;j=j+1) begin
 write_reg(12,32'h10000000); is_in_delayslot_i=k; current_inst_addr_i=32'h1000+j*4;
 case(j) 0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;5:excepttype_i=14; endcase
 tick(); current_inst_addr_i=32'h2000; is_in_delayslot_i=!k; tick();
 excepttype_i=14; tick(); excepttype_i=0; tick();
end
for(i=0;i<800;i=i+1) begin
 int_i=rnd(0); raddr_i=rnd(0); current_inst_addr_i=rnd(0); is_in_delayslot_i=rnd(0);
 we_i=(rnd(0)%3==0); waddr_i=rnd(0); data_i=rnd(0);
 // Cause writable-bit locations are not specified: do not exercise writes to CAUSE.
 if(waddr_i==13) waddr_i=14;
 case(i%19) 0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;5:excepttype_i=14;6:excepttype_i=32'hffffffff;default:excepttype_i=0; endcase
 // Avoid unspecified simultaneous software writes and hardware exceptions.
 if(we_i) excepttype_i=0;
 tick();
end
rst=1; tick(); rst=0; we_i=0; excepttype_i=0; repeat(5) tick();

done=1; $finish;
end
initial begin
    #100000000; $display("TIMEOUT"); $finish;
end
final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
end
endmodule
