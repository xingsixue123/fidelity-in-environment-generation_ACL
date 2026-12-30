`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst = 0;
logic we_i = 0;
logic [4:0] waddr_i = 0;
logic [4:0] raddr_i = 0;
logic [31:0] data_i = 0;
logic [31:0] excepttype_i = 0;
logic [5:0] int_i = 0;
logic [31:0] current_inst_addr_i = 0;
logic is_in_delayslot_i = 0;
wire [31:0] data_o_ref, data_o_dut;
wire [31:0] count_o_ref, count_o_dut;
wire [31:0] compare_o_ref, compare_o_dut;
wire [31:0] status_o_ref, status_o_dut;
wire [31:0] cause_o_ref, cause_o_dut;
wire [31:0] epc_o_ref, epc_o_dut;
wire [31:0] config_o_ref, config_o_dut;
wire [31:0] prid_o_ref, prid_o_dut;
wire timer_int_o_ref, timer_int_o_dut;

integer errors = 0, samples = 0;
integer i, j, k;
reg [31:0] random_state = 32'h19ac70e5;
function automatic [31:0] rnd;
    begin
        random_state = random_state ^ (random_state << 13);
        random_state = random_state ^ (random_state >> 17);
        random_state = random_state ^ (random_state << 5);
        rnd = random_state;
    end
endfunction
// Only X bits in the reference are don't-care; Z is compared exactly.
function automatic outputs_match(input [255:0] expected, actual, input integer bits);
    integer b;
    begin
        outputs_match = 1;
        for (b=0; b<bits; b=b+1)
            if (expected[b] !== 1'bx && expected[b] !== actual[b]) outputs_match = 0;
    end
endfunction
task check;
    reg bad;
    begin
        bad = 0;
    if ((1) && !outputs_match(data_o_ref, data_o_dut, 32)) bad = 1;
    if ((1) && !outputs_match(count_o_ref, count_o_dut, 32)) bad = 1;
    if ((1) && !outputs_match(compare_o_ref, compare_o_dut, 32)) bad = 1;
    if ((1) && !outputs_match(status_o_ref, status_o_dut, 32)) bad = 1;
    if ((1) && !outputs_match(cause_o_ref, cause_o_dut, 32)) bad = 1;
    if ((1) && !outputs_match(epc_o_ref, epc_o_dut, 32)) bad = 1;
    if ((1) && !outputs_match(config_o_ref, config_o_dut, 32)) bad = 1;
    if ((1) && !outputs_match(prid_o_ref, prid_o_dut, 32)) bad = 1;
    if ((1) && !outputs_match(timer_int_o_ref, timer_int_o_dut, 1)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
TopModule candidate(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));
task write_cp0(input [4:0] addr,input [31:0] value);
begin @(negedge clk);#2;we_i=1;waddr_i=addr;data_i=value;excepttype_i=0;
@(negedge clk);#2;we_i=0;end endtask
task exception_cp0(input [31:0] kind,pc_value,input ds);
begin @(negedge clk);#2;we_i=0;excepttype_i=kind;current_inst_addr_i=pc_value;is_in_delayslot_i=ds;
@(negedge clk);#2;excepttype_i=0;end endtask
always @(posedge clk or negedge clk) begin #1;check;end
// Also observe settled combinational responses between clock edges.
always @(rst or we_i or waddr_i or raddr_i or data_i or excepttype_i or int_i or current_inst_addr_i or is_in_delayslot_i) begin #0.2; check; end
initial begin

rst = 0; #2; rst = 1;
repeat (3) @(negedge clk); #2; rst = 0;

for(i=9;i<=16;i=i+1) if(i!=10) begin @(negedge clk);#2;raddr_i=i;end
write_cp0(9,32'hfffffffc);repeat(8) @(negedge clk);
write_cp0(9,0);write_cp0(11,12);repeat(20) @(negedge clk);
write_cp0(11,0);repeat(5) @(negedge clk);
write_cp0(12,32'h10000000);
for(i=0;i<5;i=i+1) begin
 exception_cp0(14,0,0);
 case(i) 0:exception_cp0(1,32'h1000,0);1:exception_cp0(8,32'h2004,1);2:exception_cp0(10,32'h3000,0);3:exception_cp0(12,32'h4004,1);4:exception_cp0(13,32'h5000,0);endcase
 exception_cp0(8,32'h1234,1);exception_cp0(1,32'h8888,0);
end
for(i=0;i<400;i=i+1) begin
 @(negedge clk);#2;we_i=0;excepttype_i=0;
 case(rnd()%7) 0:raddr_i=9;1:raddr_i=11;2:raddr_i=12;3:raddr_i=13;4:raddr_i=14;5:raddr_i=15;6:raddr_i=16;endcase
 if(i%5==0) begin
  we_i=1;case(rnd()%4) 0:waddr_i=9;1:waddr_i=11;2:waddr_i=12;3:waddr_i=14;endcase data_i=rnd();
 end else if(i%3==0) begin
  case(rnd()%6) 0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;5:excepttype_i=14;endcase
  is_in_delayslot_i=rnd();current_inst_addr_i=rnd();
 end
end

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
