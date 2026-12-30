`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic reset_n,
    output logic inputReady
);
    initial begin
        reset_n = 0; inputReady = 0;
        repeat (3) @(posedge clk);
        reset_n <= 1;
        repeat (1200) @(posedge clk) inputReady <= (($urandom % 3) != 0);
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic reset_n, inputReady;
    wire readM_r, readM_d;
    wire [15:0] address_r, address_d;
    wire [15:0] data_r, data_d;
    wire [15:0] num_inst_r, num_inst_d;
    wire [15:0] output_port_r, output_port_d;
    reg [15:0] imem [0:255];
    integer i, errors = 0, samples = 0;

    initial begin
        for (i = 0; i < 256; i = i + 1) imem[i] = {4'd15, 12'd29}; // HLT filler
        imem[0]  = {4'd6,  2'd0, 2'd1, 8'h12};           // LHI  R1,0x12
        imem[1]  = {4'd4,  2'd1, 2'd2, 8'h05};           // ADI  R2,R1,5
        imem[2]  = {4'd5,  2'd1, 2'd3, 8'h0F};           // ORI  R3,R1,0x0F
        imem[3]  = {4'd15, 2'd1, 2'd2, 2'd0, 6'd0};      // ADD  R0,R1,R2
        imem[4]  = {4'd15, 2'd1, 2'd2, 2'd3, 6'd1};      // SUB  R3,R1,R2
        imem[5]  = {4'd15, 2'd1, 2'd2, 2'd0, 6'd2};      // AND  R0,R1,R2
        imem[6]  = {4'd15, 2'd1, 2'd2, 2'd1, 6'd3};      // ORR  R1,R1,R2
        imem[7]  = {4'd15, 2'd1, 2'd0, 2'd2, 6'd4};      // NOT  R2,R1
        imem[8]  = {4'd15, 2'd1, 2'd0, 2'd3, 6'd5};      // TCP  R3,R1
        imem[9]  = {4'd15, 2'd1, 2'd0, 2'd0, 6'd6};      // SHL  R0,R1
        imem[10] = {4'd15, 2'd1, 2'd0, 2'd2, 6'd7};      // SHR  R2,R1
        imem[11] = {4'd15, 2'd1, 2'd0, 2'd0, 6'd28};     // WWD  R1
        imem[12] = {4'd0,  2'd1, 2'd2, 8'd1};            // BNE  R1,R2,+1
        imem[13] = {4'd4,  2'd0, 2'd3, 8'hAA};           // ADI  (skipped)
        imem[14] = {4'd1,  2'd1, 2'd1, 8'd1};            // BEQ  R1,R1,+1
        imem[15] = {4'd4,  2'd0, 2'd3, 8'h55};           // ADI  (skipped)
        imem[16] = {4'd2,  2'd1, 2'd0, 8'd1};            // BGZ  R1,+1
        imem[17] = {4'd4,  2'd0, 2'd3, 8'h11};           // ADI  (skipped)
        imem[18] = {4'd3,  2'd1, 2'd0, 8'd1};            // BLZ  R1,+1 (not taken)
        imem[19] = {4'd10, 12'd21};                       // JAL  -> 21
        imem[20] = {4'd4,  2'd0, 2'd3, 8'h22};           // ADI  (skipped)
        imem[21] = {4'd9,  12'd23};                       // JMP  -> 23
        imem[22] = {4'd4,  2'd0, 2'd3, 8'h33};           // ADI  (skipped)
        imem[23] = {4'd4,  2'd0, 2'd0, 8'h1B};           // ADI  R0,R0,27
        imem[24] = {4'd15, 2'd0, 2'd0, 2'd0, 6'd25};     // JPR  -> R0=27
        imem[25] = {4'd4,  2'd0, 2'd3, 8'h44};           // ADI  (skipped)
        imem[26] = {4'd4,  2'd0, 2'd3, 8'h55};           // ADI  (skipped)
        imem[27] = {4'd4,  2'd0, 2'd0, 8'h05};           // ADI  R0,R0,5 -> 32
        imem[28] = {4'd15, 2'd0, 2'd0, 2'd2, 6'd26};     // JRL  -> R0=32, R2=29
        imem[29] = {4'd4,  2'd0, 2'd3, 8'h66};           // ADI  (skipped)
        imem[32] = {4'd15, 2'd2, 2'd0, 2'd0, 6'd28};     // WWD  R2 (=29)
        imem[33] = {4'd15, 12'd29};                       // HLT
    end

    assign data_r = readM_r ? imem[address_r[7:0]] : 16'bz;
    assign data_d = readM_d ? imem[address_d[7:0]] : 16'bz;

    stimulus_gen stim(.clk(clk), .reset_n(reset_n), .inputReady(inputReady));
    RefModule r(.readM(readM_r), .address(address_r), .data(data_r), .inputReady(inputReady),
                .reset_n(reset_n), .clk(clk), .num_inst(num_inst_r), .output_port(output_port_r));
    TopModule d(.readM(readM_d), .address(address_d), .data(data_d), .inputReady(inputReady),
                .reset_n(reset_n), .clk(clk), .num_inst(num_inst_d), .output_port(output_port_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({readM_r, address_r, num_inst_r, output_port_r} !==
            {readM_d, address_d, num_inst_d, output_port_d}) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #3000000; $display("TIMEOUT"); $finish; end
endmodule
