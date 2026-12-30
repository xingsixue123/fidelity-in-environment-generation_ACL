`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    reg clk;
    reg rst_n;
    logic winc;
    logic rinc;
    logic [8-1:0] wdata;
    logic wfull_ref, wfull_dut;
    logic rempty_ref, rempty_dut;
    logic [8-1:0] rdata_ref, rdata_dut;
    initial begin clk = 1'b0; forever #5 clk = ~clk; end

    task drive_inputs;
        begin
            winc = $urandom & 1'b1;
            rinc = $urandom & 1'b1;
            wdata = $urandom;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({wfull_ref, rempty_ref, rdata_ref}) !== ({wfull_dut, rempty_dut, rdata_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask

    always @(posedge clk or negedge clk) take_sample;



    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref),
        .rempty(rempty_ref),
        .rdata(rdata_ref)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_dut),
        .rempty(rempty_dut),
        .rdata(rdata_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        winc = 1'b0;
        rinc = 1'b0;
        wdata = '0;
        rst_n = 1'b0;
        repeat (5) @(posedge clk);
        rst_n = 1'b1;
        repeat (10000) begin
            iteration = iteration + 1;
            if ((iteration % 97) == 0) begin
                rst_n = 1'b0;
            end else begin
                rst_n = 1'b1;
            end
            @(negedge clk);
            drive_inputs;
            #1;
            take_sample;
        end
        #10;
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule

module dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata, input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata); reg [WIDTH-1:0] provided_memory [0:DEPTH-1]; always @(posedge wclk) begin if (wenc) provided_memory[waddr] <= wdata; end always @(posedge rclk) begin if (renc) rdata <= provided_memory[raddr]; end endmodule

