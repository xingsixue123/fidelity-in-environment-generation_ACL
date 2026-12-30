`timescale 1ps/1ps
module tb #(parameter WIDTH=8, parameter DEPTH=16);
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic wrstn;
    logic rrstn;
    logic winc;
    logic rinc;
    logic [WIDTH-1:0] wdata;
    logic wclk = 1'b0;
    logic rclk = 1'b0;
    always #5 wclk = ~wclk;
    always #5 rclk = ~rclk;
    wire  ref_wfull;
    wire  cand_wfull;
    wire  ref_rempty;
    wire  cand_rempty;
    wire [WIDTH-1:0] ref_rdata;
    wire [WIDTH-1:0] cand_rdata;

    RefModule reference (
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(ref_wfull),
        .rempty(ref_rempty),
        .rdata(ref_rdata)
    );

    TopModule candidate (
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(cand_wfull),
        .rempty(cand_rempty),
        .rdata(cand_rdata)
    );

    initial wrstn = 1'b0;
    initial rrstn = 1'b0;
    initial winc = '0;
    initial rinc = '0;
    initial wdata = '0;

    task automatic randomize_inputs(input integer step);
        begin
            winc = $urandom & 1;
            rinc = $urandom & 1;
            wdata = $urandom % (2 ** WIDTH);
        end
    endtask

    always @(posedge wclk) begin
        #9;
        samples = samples + 1;
        if (ref_wfull !== cand_wfull || ref_rempty !== cand_rempty || ref_rdata !== cand_rdata) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge wclk);
        wrstn = 1'b1;
        rrstn = 1'b1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge wclk);
            #1;
            randomize_inputs(cycle);
            if (cycle % 97 == 96) wrstn = 1'b0;
            if (cycle % 97 == 0 && cycle != 0) wrstn = 1'b1;
            if (cycle % 97 == 96) rrstn = 1'b0;
            if (cycle % 97 == 0 && cycle != 0) rrstn = 1'b1;
            #(10 - 2);
        end
        #20;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule

module dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8) (
    input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
    input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata
);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
    always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule
