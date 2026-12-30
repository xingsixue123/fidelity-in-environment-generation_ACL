`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic winc = 0;
logic rinc = 0;
logic [7:0] wdata = 0;
wire wfull_ref, wfull_dut;
wire rempty_ref, rempty_dut;
wire [7:0] rdata_ref, rdata_dut;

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
    if ((1) && !outputs_match(wfull_ref, wfull_dut, 1)) bad = 1;
    if ((1) && !outputs_match(rempty_ref, rempty_dut, 1)) bad = 1;
    if ((1) && !outputs_match(rdata_ref, rdata_dut, 8)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
TopModule candidate(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));
wire wfull4_ref,rempty4_ref,wfull4_dut,rempty4_dut,wfull32_ref,rempty32_ref,wfull32_dut,rempty32_dut;
wire [7:0] rdata4_ref,rdata4_dut,rdata32_ref,rdata32_dut;
RefModule #(.WIDTH(8),.DEPTH(4)) ref4(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull4_ref),.rempty(rempty4_ref),.rdata(rdata4_ref));
TopModule #(.WIDTH(8),.DEPTH(4)) dut4(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull4_dut),.rempty(rempty4_dut),.rdata(rdata4_dut));
RefModule #(.WIDTH(8),.DEPTH(32)) ref32(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull32_ref),.rempty(rempty32_ref),.rdata(rdata32_ref));
TopModule #(.WIDTH(8),.DEPTH(32)) dut32(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull32_dut),.rempty(rempty32_dut),.rdata(rdata32_dut));
always @(posedge clk or negedge clk or negedge rst_n) begin
 #1;
 samples=samples+1;
 if(!outputs_match({wfull4_ref,rempty4_ref,rdata4_ref,wfull32_ref,rempty32_ref,rdata32_ref},
             {wfull4_dut,rempty4_dut,rdata4_dut,wfull32_dut,rempty32_dut,rdata32_dut},20)) errors=errors+1;
end
always @(posedge clk or negedge clk) begin #1; check; end
always @(negedge rst_n) begin #1; check; end
// Also observe settled combinational responses between clock edges.
always @(rst_n or winc or rinc or wdata) begin #0.2; check; end
initial begin

rst_n = 1; #2; rst_n = 0;
repeat (3) @(negedge clk); #2; rst_n = 1;


for(j=0;j<4;j=j+1) begin
 @(negedge clk);#2;winc=1;rinc=0;
 for(i=0;i<40;i=i+1) begin wdata=rnd();@(negedge clk);#2;end
 winc=1;rinc=1;repeat(8) @(negedge clk);
 #2;winc=0;rinc=1;repeat(45) @(negedge clk);
 #2;winc=1;rinc=1;repeat(10) @(negedge clk);
end
repeat(1800) begin @(negedge clk);#2;winc=rnd();rinc=rnd();wdata=rnd();end
@(negedge clk);#2;winc=0;rinc=0;
@(negedge clk); #2;  rst_n=0; #2; check; repeat(3) @(negedge clk); #2; rst_n=1;
repeat(500) begin @(negedge clk);#2;winc=rnd();rinc=rnd();wdata=rnd();end

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
