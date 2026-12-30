`timescale 1ns/1ps
module tb;
logic inputReady = 0;
logic reset_n = 0;
logic clk = 0;
wire readM_ref, readM_dut;
wire [15:0] address_ref, address_dut;
wire [15:0] num_inst_ref, num_inst_dut;
wire [15:0] output_port_ref, output_port_dut;
tri [15:0] data;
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
    if ((1) && !outputs_match(readM_ref, readM_dut, 1)) bad = 1;
    if ((1) && !outputs_match(address_ref, address_dut, 16)) bad = 1;
    if ((1) && !outputs_match(num_inst_ref, num_inst_dut, 16)) bad = 1;
    if ((1) && !outputs_match(output_port_ref, output_port_dut, 16)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.inputReady(inputReady), .reset_n(reset_n), .clk(clk), .data(data), .readM(readM_ref), .address(address_ref), .num_inst(num_inst_ref), .output_port(output_port_ref));
TopModule candidate(.inputReady(inputReady), .reset_n(reset_n), .clk(clk), .data(data), .readM(readM_dut), .address(address_dut), .num_inst(num_inst_dut), .output_port(output_port_dut));
reg [15:0] program_mem[0:255];
reg [15:0] memory_word=0;
integer mi;
assign data=inputReady?memory_word:16'bz;
function automatic [15:0] itype(input [3:0] op,input [1:0] rs,rt,input [7:0] imm);
 itype={op,rs,rt,imm};endfunction
function automatic [15:0] rtype(input [1:0] rs,rt,rd,input [5:0] fn);
 rtype={4'hf,rs,rt,rd,fn};endfunction
initial begin
 for(mi=0;mi<256;mi=mi+1) program_mem[mi]=16'h9018;
 program_mem[0]=itype(4,0,0,5);
 program_mem[1]=itype(4,0,1,8'hfd);
 program_mem[2]=itype(6,0,2,8'h12);
 program_mem[3]=itype(5,2,2,8'h34);
 program_mem[4]=rtype(0,1,3,0);
 program_mem[5]=rtype(3,0,0,28);
 program_mem[6]=rtype(3,1,3,1);
 program_mem[7]=rtype(3,2,2,3);
 program_mem[8]=rtype(2,0,0,28);
 program_mem[9]=itype(1,0,3,2);
 program_mem[10]=itype(4,0,1,8'h77);
 program_mem[11]=itype(1,0,1,2);
 program_mem[12]=itype(4,1,1,8'hfe);
 program_mem[13]=rtype(1,0,0,28);
 program_mem[14]=itype(5,1,1,8'h81);
 program_mem[15]=rtype(1,0,0,28);
 program_mem[16]=16'h9012;
 program_mem[17]=itype(4,0,0,99);
 program_mem[18]=itype(4,0,0,8'hff);
 program_mem[19]=rtype(0,0,0,28);
 program_mem[20]=itype(1,0,3,2);
 program_mem[21]=16'h9017;
 program_mem[22]=itype(4,0,0,8'h55);
 program_mem[23]=rtype(2,0,0,28);
 program_mem[24]=16'h9018;
end
always @(negedge clk) begin
 #2;
 if(!reset_n) begin inputReady=0;memory_word=0;end
 else if(readM_ref || readM_dut) begin
  inputReady=(rnd()%4!=0);
  if(readM_ref) memory_word=program_mem[address_ref[7:0]];
  else memory_word=program_mem[address_dut[7:0]];
 end else inputReady=0;
end
always @(posedge clk or negedge clk) begin #1; check; end
always @(negedge reset_n) begin #1; check; end
// Also observe settled combinational responses between clock edges.
always @(inputReady or reset_n) begin #0.2; check; end
initial begin

reset_n = 1; #2; reset_n = 0;
repeat (3) @(negedge clk); #2; reset_n = 1;

repeat(500) @(negedge clk);
@(negedge clk);#2;reset_n=0;#2;check;repeat(3) @(negedge clk);#2;reset_n=1;
repeat(500) @(negedge clk);

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
