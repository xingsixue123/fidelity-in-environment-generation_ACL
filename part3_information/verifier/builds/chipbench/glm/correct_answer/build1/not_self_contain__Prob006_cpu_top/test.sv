`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    reg [15:0] memory0 [0:255];
    reg [15:0] memory1 [0:255];
    logic inputReady;
    logic reset_n;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire  ref_readM;
    wire  cand_readM;
    wire [15:0] ref_address;
    wire [15:0] cand_address;
    wire [15:0] ref_data;
    wire [15:0] cand_data;
    wire [15:0] ref_num_inst;
    wire [15:0] cand_num_inst;
    wire [15:0] ref_output_port;
    wire [15:0] cand_output_port;

    RefModule reference (
        .readM(ref_readM),
        .address(ref_address),
        .data(ref_data),
        .inputReady(inputReady),
        .reset_n(reset_n),
        .clk(clk),
        .num_inst(ref_num_inst),
        .output_port(ref_output_port)
    );

    TopModule candidate (
        .readM(cand_readM),
        .address(cand_address),
        .data(cand_data),
        .inputReady(inputReady),
        .reset_n(reset_n),
        .clk(clk),
        .num_inst(cand_num_inst),
        .output_port(cand_output_port)
    );

    assign ref_data = (ref_readM && inputReady) ? memory0[ref_address[7:0]] : 16'bz;
    assign cand_data = (cand_readM && inputReady) ? memory1[cand_address[7:0]] : 16'bz;
    always @(negedge clk) begin
        if (!ref_readM && ref_data !== 16'bz && ref_data !== 16'hxxxx)
            memory0[ref_address[7:0]] <= ref_data;
        if (!cand_readM && cand_data !== 16'bz && cand_data !== 16'hxxxx)
            memory1[cand_address[7:0]] <= cand_data;
    end
    initial begin : load_cpu_program
        integer address;
        memory0[16'h0000] = 16'h4105;
        memory0[16'h0001] = 16'hf41c;
        memory0[16'h0002] = 16'h4203;
        memory0[16'h0003] = 16'hf2c0;
        memory0[16'h0004] = 16'hfc1c;
        memory0[16'h0005] = 16'hf01d;
        memory1[16'h0000] = 16'h4105;
        memory1[16'h0001] = 16'hf41c;
        memory1[16'h0002] = 16'h4203;
        memory1[16'h0003] = 16'hf2c0;
        memory1[16'h0004] = 16'hfc1c;
        memory1[16'h0005] = 16'hf01d;
        for (address = 6; address < 256; address = address + 1) begin
            memory0[address] = 16'hf01d;
            memory1[address] = 16'hf01d;
        end
    end

    initial reset_n = 1'b0;
    initial inputReady = '0;

    task automatic randomize_inputs(input integer step);
        begin
            inputReady = (step % 7 != 0);
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_readM !== cand_readM || ref_address !== cand_address || ref_data !== cand_data || ref_num_inst !== cand_num_inst || ref_output_port !== cand_output_port) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge clk);
        reset_n = 1'b1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge clk);
            #1;
            randomize_inputs(cycle);
            if (cycle % 97 == 96) reset_n = 1'b0;
            if (cycle % 97 == 0 && cycle != 0) reset_n = 1'b1;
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
