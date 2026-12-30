`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic reset_n;
    logic inputReady;
    wire [15:0] data;
    wire readM_ref, readM_dut;
    wire [15:0] address_ref, address_dut;
    wire [15:0] num_inst_ref, num_inst_dut;
    wire [15:0] output_port_ref, output_port_dut;
    reg [15:0] mem [0:63];

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    always #5 clk = ~clk;

    task check;
        begin
            samples = samples + 1;
            if (readM_ref !== readM_dut) begin errors++; if (first_err==0) first_err=$time; end
            if (address_ref !== address_dut) begin errors++; if (first_err==0) first_err=$time; end
            if (num_inst_ref !== num_inst_dut) begin errors++; if (first_err==0) first_err=$time; end
            if (output_port_ref !== output_port_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    assign data = reset_n ? mem[address_ref[5:0]] : 16'bz;

    RefModule ref_i (
        .readM(readM_ref), .address(address_ref), .data(data),
        .inputReady(inputReady), .reset_n(reset_n), .clk(clk),
        .num_inst(num_inst_ref), .output_port(output_port_ref)
    );

    TopModule dut_i (
        .readM(readM_dut), .address(address_dut), .data(data),
        .inputReady(inputReady), .reset_n(reset_n), .clk(clk),
        .num_inst(num_inst_dut), .output_port(output_port_dut)
    );

    initial begin
        mem[0] = 16'h6120; // LHI r0, 0x12
        mem[1] = 16'h5034; // ORI r0, r0, 0x34
        mem[2] = 16'h4401; // ADI r1, r0, 1
        mem[3] = 16'hf080; // ADD r2, r0, r1
        mem[4] = 16'hf81c; // WWD r2
        mem[5] = 16'hf4c1; // SUB r3, r1, r0
        mem[6] = 16'hfc1c; // WWD r3
        mem[7] = 16'hf082; // AND r2, r0, r1
        mem[8] = 16'hf81c; // WWD r2
        mem[9] = 16'hf083; // OR r2, r0, r1
        mem[10] = 16'hf81c; // WWD r2
        mem[11] = 16'hf0c4; // NOT r1, r0
        mem[12] = 16'hf41c; // WWD r1
        mem[13] = 16'hf0c5; // TCP r1, r0
        mem[14] = 16'hf41c; // WWD r1
        mem[15] = 16'hf0c6; // SHL r1, r0
        mem[16] = 16'hf41c; // WWD r1
        mem[17] = 16'hf0c7; // SHR r1, r0
        mem[18] = 16'hf41c; // WWD r1
        mem[19] = 16'h0202; // BNE r0,r1,+2
        mem[20] = 16'hf01c; // WWD r0 (skipped)
        mem[21] = 16'h1202; // BEQ r0,r1,+2 (not taken)
        mem[22] = 16'hf01c; // WWD r0
        mem[23] = 16'h2202; // BGZ r0,+2
        mem[24] = 16'hf01c; // WWD r0 (skipped)
        mem[25] = 16'h3202; // BLZ r0,+2 (not taken)
        mem[26] = 16'hf01d; // HLT
        for (integer i = 27; i < 64; i++) mem[i] = 16'hf81d;
        reset_n = 0; inputReady = 0;
        repeat (4) @(posedge clk);
        #1 check();
        reset_n = 1; inputReady = 1;
        repeat (60) begin
            @(posedge clk); #1 check(); #4 check();
        end
        $display("Mismatches: %0d in %0d samples", errors, samples);
        if (errors) $display("First mismatch at %0t", first_err);
        $finish;
    end

    initial begin
        #100000;
        $display("TIMEOUT");
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end
endmodule
