`timescale 1ps/1ps
module tb;
reg clk = 0;
always #5 clk = ~clk;
integer stats_errors = 0;
integer stats_samples = 0;
reg reset_n = 0;
reg inputReady = 1;
wire ref_readM;
wire [15:0] ref_address;
wire [15:0] ref_num_inst;
wire [15:0] ref_output_port;
wire dut_readM;
wire [15:0] dut_address;
wire [15:0] dut_num_inst;
wire [15:0] dut_output_port;
wire [15:0] data;
reg [15:0] prog [0:15];

RefModule ref_i(.readM(ref_readM), .address(ref_address), .data(data), .inputReady(inputReady),
    .reset_n(reset_n), .clk(clk), .num_inst(ref_num_inst), .output_port(ref_output_port));
TopModule dut_i(.readM(dut_readM), .address(dut_address), .data(data), .inputReady(inputReady),
    .reset_n(reset_n), .clk(clk), .num_inst(dut_num_inst), .output_port(dut_output_port));

assign data = ref_readM ? prog[ref_address] : (dut_readM ? prog[dut_address] : 16'bz);

task sample;
    begin
        stats_samples = stats_samples + 1;
        if (!(ref_readM === 1'bx) && ref_readM !== dut_readM) stats_errors = stats_errors + 1;
        if (!(ref_address === 16'bx) && ref_address !== dut_address) stats_errors = stats_errors + 1;
        if (!(ref_num_inst === 16'bx) && ref_num_inst !== dut_num_inst) stats_errors = stats_errors + 1;
        if (!(ref_output_port === 16'bx) && ref_output_port !== dut_output_port) stats_errors = stats_errors + 1;
    end
endtask

always @(posedge clk) begin #3 sample; end
always @(negedge clk) begin #3 sample; end

initial begin
    prog[0] = 16'h4005;
    prog[1] = 16'h4003;
    prog[2] = 16'hF01C;
    prog[3] = 16'h6112;
    prog[4] = 16'h5534;
    prog[5] = 16'hF180;
    prog[6] = 16'hF881;
    prog[7] = 16'hF983;
    prog[8] = 16'h1A02;
    prog[9] = 16'h9008;
    prog[10] = 16'h900A;
    reset_n = 0;
    repeat (4) @(posedge clk);
    #2 reset_n = 1;
    repeat (250) @(posedge clk);
    #2 reset_n = 0;
    repeat (4) @(posedge clk);
    #2 reset_n = 1;
    repeat (250) @(posedge clk);
    $finish;
end

initial begin
    #2000000;
    $display("TIMEOUT");
    $finish;
end
final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
endmodule
