`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic winc = 0;
logic rinc = 0;
logic [7:0] wdata = 0;
wire wfull_ref;
wire wfull_dut;
wire rempty_ref;
wire rempty_dut;
wire [7:0] rdata_ref;
wire [7:0] rdata_dut;
integer errors=0, samples=0;
integer i,j,k;
reg [31:0] rng=32'h6d2b79f5;
function automatic [31:0] random_word;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        random_word=rng;
    end
endfunction
// Reference X bits are unconstrained; known bits (including Z) must match.
function automatic same(input integer width, input [255:0] expected, actual);
    integer b;
    begin
        same=1;
        for(b=0;b<width;b=b+1)
            if(expected[b] !== 1'bx && expected[b] !== actual[b]) same=0;
    end
endfunction
RefModule reference(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

wire wf4r,wf4d,re4r,re4d; wire [7:0] rd4r,rd4d;
RefModule #(.WIDTH(8),.DEPTH(4)) fifo4r(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf4r),.rempty(re4r),.rdata(rd4r));
TopModule #(.WIDTH(8),.DEPTH(4)) fifo4d(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf4d),.rempty(re4d),.rdata(rd4d));
wire wf32r,wf32d,re32r,re32d; wire [7:0] rd32r,rd32d;
RefModule #(.WIDTH(8),.DEPTH(32)) fifo32r(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf32r),.rempty(re32r),.rdata(rd32r));
TopModule #(.WIDTH(8),.DEPTH(32)) fifo32d(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf32d),.rempty(re32d),.rdata(rd32d));
wire extra_bad=!same(10,{wf4r,re4r,rd4r},{wf4d,re4d,rd4d}) || !same(10,{wf32r,re32r,rd32r},{wf32d,re32d,rd32d});

always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(1, wfull_ref, wfull_dut)) || (!same(1, rempty_ref, rempty_dut)) || (!same(8, rdata_ref, rdata_dut)) || (extra_bad)) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask

initial begin
    
    rst_n=1; #1; rst_n=0; #1; check; repeat(3) @(negedge clk); #2; rst_n=1;
    
repeat(3) begin
 step; rinc=1; winc=0; repeat(40) step;
 step; rinc=0; winc=1;
 for(i=0;i<40;i=i+1) begin step; wdata=i*13+7; end
 step; rinc=1; winc=1; repeat(45) begin step; wdata=random_word(); end
 step; winc=0; repeat(40) step;
 step; winc=1; rinc=1; repeat(45) begin step; wdata=random_word(); end
end
repeat(2200) begin step; winc=random_word(); rinc=random_word(); wdata=random_word(); end
step; winc=0; rinc=0; step; #1; rst_n=0; #1; check; repeat(2) step; rst_n=1;
repeat(100) begin step; winc=random_word(); rinc=random_word(); wdata=random_word(); end

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

// Supplied RAM, shared as a module definition (each instance has its own storage).
module dual_port_RAM #(parameter DEPTH=16, parameter WIDTH=8)(
 input wclk,wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
 input rclk,renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule

