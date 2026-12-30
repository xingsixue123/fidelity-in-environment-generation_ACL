`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg pass_request = '0;
wire [8-1:0] clock_ref, clock_dut;
wire red_ref, red_dut;
wire yellow_ref, yellow_dut;
wire green_ref, green_dut;
RefModule reference (
    .clk(clk),
    .rst_n(rst_n),
    .pass_request(pass_request),
    .clock(clock_ref),
    .red(red_ref),
    .yellow(yellow_ref),
    .green(green_ref)
);
TopModule candidate (
    .clk(clk),
    .rst_n(rst_n),
    .pass_request(pass_request),
    .clock(clock_dut),
    .red(red_dut),
    .yellow(yellow_dut),
    .green(green_dut)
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
if ({clock_ref,red_ref,yellow_ref,green_ref} !== {clock_dut,red_dut,yellow_dut,green_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {clock_ref,red_ref,yellow_ref,green_ref}, {clock_dut,red_dut,yellow_dut,green_dut});
            end
        end
    end
endtask
task tick;
    begin
        #1; check(); #3; clk=1; #1; check();
        #4; clk=0; #1; check();
    end
endtask

initial begin
rst_n=0; repeat(2) tick(); enabled=1; #1; check(); rst_n=1;
repeat(320) tick();
// Request in every green-countdown position, checking >10 and <=10 cases.
for(i=1;i<=60;i=i+1) begin
 rst_n=0; pass_request=0; #1; check(); tick(); rst_n=1;
 repeat(13) tick(); repeat(60-i) tick();
 pass_request=1; tick(); pass_request=0; repeat(90) tick();
end
for(i=0;i<1000;i=i+1) begin pass_request=(rnd(0)%9==0); tick(); end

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
