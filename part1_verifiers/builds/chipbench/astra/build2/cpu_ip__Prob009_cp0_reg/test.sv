`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst = 0;
reg we_i = 0;
reg [4:0] waddr_i = 0;
reg [4:0] raddr_i = 0;
reg [31:0] data_i = 0;
reg [31:0] excepttype_i = 0;
reg [5:0] int_i = 0;
reg [31:0] current_inst_addr_i = 0;
reg is_in_delayslot_i = 0;
wire [31:0] data_o_ref;
wire [31:0] data_o_dut;
wire [31:0] count_o_ref;
wire [31:0] count_o_dut;
wire [31:0] compare_o_ref;
wire [31:0] compare_o_dut;
wire [31:0] status_o_ref;
wire [31:0] status_o_dut;
wire [31:0] cause_o_ref;
wire [31:0] cause_o_dut;
wire [31:0] epc_o_ref;
wire [31:0] epc_o_dut;
wire [31:0] config_o_ref;
wire [31:0] config_o_dut;
wire [31:0] prid_o_ref;
wire [31:0] prid_o_dut;
wire timer_int_o_ref;
wire timer_int_o_dut;
RefModule oracle(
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
TopModule dut(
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
bit checking=0, completed=0;
integer i,j,k,t;
reg [31:0] rng=32'h72a40d19;
function [31:0] rnd;
 begin rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng; end
endfunction
function [31:0] edgeval(input integer x);
 begin case(x%10)
 0:edgeval=0;1:edgeval=1;2:edgeval=32'hffffffff;3:edgeval=32'h80000000;
 4:edgeval=32'h7fffffff;5:edgeval=32'haaaaaaaa;6:edgeval=32'h55555555;
 7:edgeval=31;8:edgeval=32;default:edgeval=32'hffffffe0; endcase end
endfunction
task check;
 reg bad;
 begin if(checking) begin
 bad=0; samples=samples+1;
 if (data_o_dut !== data_o_ref) begin bad=1; if(errors<8) $display("data_o: expected %h got %h at %0t", data_o_ref,data_o_dut,$time); end
if (count_o_dut !== count_o_ref) begin bad=1; if(errors<8) $display("count_o: expected %h got %h at %0t", count_o_ref,count_o_dut,$time); end
if (compare_o_dut !== compare_o_ref) begin bad=1; if(errors<8) $display("compare_o: expected %h got %h at %0t", compare_o_ref,compare_o_dut,$time); end
if (status_o_dut !== status_o_ref) begin bad=1; if(errors<8) $display("status_o: expected %h got %h at %0t", status_o_ref,status_o_dut,$time); end
if (cause_o_dut !== cause_o_ref) begin bad=1; if(errors<8) $display("cause_o: expected %h got %h at %0t", cause_o_ref,cause_o_dut,$time); end
if (epc_o_dut !== epc_o_ref) begin bad=1; if(errors<8) $display("epc_o: expected %h got %h at %0t", epc_o_ref,epc_o_dut,$time); end
if (config_o_dut !== config_o_ref) begin bad=1; if(errors<8) $display("config_o: expected %h got %h at %0t", config_o_ref,config_o_dut,$time); end
if (prid_o_dut !== prid_o_ref) begin bad=1; if(errors<8) $display("prid_o: expected %h got %h at %0t", prid_o_ref,prid_o_dut,$time); end
if (timer_int_o_dut !== timer_int_o_ref) begin bad=1; if(errors<8) $display("timer_int_o: expected %h got %h at %0t", timer_int_o_ref,timer_int_o_dut,$time); end
 if(bad) errors=errors+1;
 end end
endtask

task tick; begin
 #2; check(); #3; clk=1; #1; check(); #4; clk=0; #1; check();
end endtask
task reset_again; begin
 rst=1; tick(); tick(); rst=0; #1; check();
end endtask


initial begin

rst=0; #2; rst=1; #1; tick(); tick(); checking=1; check(); rst=0; #1; check();
// Default registers and every read address.
for(i=0;i<32;i=i+1)begin raddr_i=i;tick();end
we_i=1;waddr_i=9;data_i=32'hfffffffc;tick();we_i=0;repeat(8)tick();
we_i=1;waddr_i=9;data_i=0;tick();waddr_i=11;data_i=7;tick();we_i=0;repeat(15)tick();
we_i=1;waddr_i=11;data_i=0;tick();we_i=0;repeat(5)tick();
for(i=0;i<32;i=i+1)begin we_i=1;waddr_i=i;data_i=rnd();raddr_i=i;int_i=rnd();tick();we_i=0;tick();end
for(i=0;i<16;i=i+1)begin
 excepttype_i=14;tick();excepttype_i=i;is_in_delayslot_i=i%2;current_inst_addr_i=rnd();tick();
 current_inst_addr_i=rnd();is_in_delayslot_i=!is_in_delayslot_i;tick();excepttype_i=0;tick();end
for(i=0;i<700;i=i+1)begin
 raddr_i=rnd();int_i=rnd();current_inst_addr_i=rnd();is_in_delayslot_i=rnd();
 we_i=(i%3==0);waddr_i=rnd();data_i=rnd();excepttype_i=we_i?0:rnd()%16;tick();
 if(i==349)begin rst=1;tick();rst=0;end
end
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
