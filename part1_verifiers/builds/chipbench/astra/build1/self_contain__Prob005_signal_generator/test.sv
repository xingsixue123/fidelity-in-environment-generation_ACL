`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg [2-1:0] wave_choice = '0;
wire [5-1:0] wave_ref, wave_dut;
RefModule reference (
    .clk(clk),
    .rst_n(rst_n),
    .wave_choice(wave_choice),
    .wave(wave_ref)
);
TopModule candidate (
    .clk(clk),
    .rst_n(rst_n),
    .wave_choice(wave_choice),
    .wave(wave_dut)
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
if ({wave_ref} !== {wave_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {wave_ref}, {wave_dut});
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
repeat(85) tick();
wave_choice=1; repeat(100) tick(); wave_choice=2; repeat(160) tick();
for(k=0;k<3;k=k+1) begin
 rst_n=0; #1; check(); tick(); rst_n=1; wave_choice=k; repeat(125) tick();
end
// Switch at different amplitudes; maintain the amplitude across selection changes.
for(i=0;i<24;i=i+1) begin wave_choice=1; repeat(i+1) tick(); wave_choice=2; repeat(43) tick(); wave_choice=0; repeat(43) tick(); end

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
