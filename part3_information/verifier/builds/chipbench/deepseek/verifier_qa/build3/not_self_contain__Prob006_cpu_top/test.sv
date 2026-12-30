`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg reset_n;
    wire readM_ref, readM_dut;
    wire [15:0] address_ref, address_dut;
    wire [15:0] data;
    wire inputReady;
    wire [15:0] num_inst_ref, num_inst_dut;
    wire [15:0] output_port_ref, output_port_dut;
    integer errors = 0, samples = 0, i;

    reg [15:0] mem [0:255];
    reg data_oe;
    reg [15:0] data_drive;
    wire ref_req = (readM_ref === 1'b1);
    wire dut_req = (readM_dut === 1'b1);

    always @(*) begin
        data_oe = 1'b0;
        data_drive = 16'd0;
        if (ref_req) begin
            data_oe = 1'b1;
            data_drive = mem[address_ref[7:0]];
        end else if (dut_req) begin
            data_oe = 1'b1;
            data_drive = mem[address_dut[7:0]];
        end
    end
    assign inputReady = data_oe;
    assign data = data_oe ? data_drive : 16'bz;

    RefModule r(.readM(readM_ref), .address(address_ref), .data(data), .inputReady(inputReady),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_ref), .output_port(output_port_ref));
    TopModule d(.readM(readM_dut), .address(address_dut), .data(data), .inputReady(inputReady),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_dut), .output_port(output_port_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (readM_ref !== readM_dut) errors = errors + 1;
            if (num_inst_ref !== num_inst_dut) errors = errors + 1;
            if (output_port_ref !== output_port_dut) errors = errors + 1;
            if (address_ref !== address_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        for (i = 0; i < 256; i = i + 1) mem[i] = 16'h0000;
        mem[0]  = 16'h4105; // ADI r1, r0, 5
        mem[1]  = 16'h6212; // LHI r2, 0x12
        mem[2]  = 16'h5B34; // ORI r3, r2, 0x34
        mem[3]  = 16'h4403; // ADI r4, r0, 3
        mem[4]  = 16'hF940; // ADD r5, r1, r4
        mem[5]  = 16'hF981; // SUB r6, r1, r4
        mem[6]  = 16'hF9C3; // ORR r7, r1, r4
        mem[7]  = 16'hF41C; // WWD r5
        mem[8]  = 16'h1801; // BEQ r1, r4, +1 (not taken)
        mem[9]  = 16'h2402; // BEQ r4, r4, +2 (taken to 11)
        mem[10] = 16'hF81C; // WWD r6 (skipped)
        mem[11] = 16'hFC1C; // WWD r7
        mem[12] = 16'h9000; // JMP 0

        reset_n = 1'b0;
        #1 check;
        repeat (3) @(posedge clk);
        @(negedge clk) reset_n = 1'b1;
        #1 check;
        repeat (300) @(posedge clk);
        @(negedge clk) reset_n = 1'b0;
        #1 check;
        repeat (2) @(posedge clk);
        @(negedge clk) reset_n = 1'b1;
        #1 check;
        repeat (150) @(posedge clk);
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
