`timescale 1ns/1ps

module tb_mem(
    input clk,
    input reset_n,
    input readM,
    input inputReady,
    input [15:0] address,
    inout [15:0] data
);
    reg [15:0] mem [0:1023];
    reg [1:0] phase;
    reg [15:0] instr;
    reg [15:0] drv;
    reg drive;
    wire [3:0] opcode = instr[15:12];
    wire [5:0] func = instr[5:0];
    wire is_lwd = (opcode == 4'd7);
    wire is_swd = (opcode == 4'd8);
    wire is_rwd = (opcode == 4'd15) && (func == 6'd27);
    integer i;

    assign data = drive ? drv : 16'bz;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            phase <= 2'd0;
            instr <= 16'd0;
        end else begin
            case (phase)
                2'd0: begin
                    if (readM && inputReady) begin
                        instr <= mem[address];
                        phase <= 2'd1;
                    end
                end
                2'd1: begin
                    phase <= (is_lwd || is_swd) ? 2'd2 : 2'd0;
                end
                2'd2: begin
                    if (inputReady) begin
                        if (is_swd) mem[address] <= data;
                        phase <= 2'd3;
                    end
                end
                2'd3: phase <= 2'd0;
                default: phase <= 2'd0;
            endcase
        end
    end

    always @(*) begin
        drive = 1'b0;
        drv = 16'd0;
        if (readM && phase == 2'd0) begin
            drv = mem[address];
            drive = 1'b1;
        end else if (readM && phase == 2'd2 && is_lwd) begin
            drv = mem[address];
            drive = 1'b1;
        end else if (phase == 2'd1 && is_rwd) begin
            drv = 16'hA55A;
            drive = 1'b1;
        end
    end
endmodule

module tb;
    reg clk=0;
    always #5 clk = ~clk;

    reg reset_n = 0;
    reg inputReady = 1;

    wire readM_r, readM_d;
    wire [15:0] address_r, address_d;
    wire [15:0] data_r, data_d;
    wire [15:0] num_inst_r, num_inst_d;
    wire [15:0] output_port_r, output_port_d;

    wire [49:0] all_r = {readM_r, address_r, num_inst_r, output_port_r};
    wire [49:0] all_d = {readM_d, address_d, num_inst_d, output_port_d};

    RefModule r(.readM(readM_r), .address(address_r), .data(data_r), .inputReady(inputReady),
                .reset_n(reset_n), .clk(clk), .num_inst(num_inst_r), .output_port(output_port_r));
    tb_mem rmem(.clk(clk), .reset_n(reset_n), .readM(readM_r), .inputReady(inputReady),
                .address(address_r), .data(data_r));

    TopModule d(.readM(readM_d), .address(address_d), .data(data_d), .inputReady(inputReady),
                .reset_n(reset_n), .clk(clk), .num_inst(num_inst_d), .output_port(output_port_d));
    tb_mem dmem(.clk(clk), .reset_n(reset_n), .readM(readM_d), .inputReady(inputReady),
                .address(address_d), .data(data_d));

    integer errors=0, samples=0, i;

    task check; begin
        samples = samples + 1;
        if (all_r !== all_d) begin
            errors = errors + 1;
            if (errors <= 20) $display("MISMATCH t=%0t ref=%b dut=%b", $time, all_r, all_d);
        end
    end endtask

    always @(posedge clk) begin #1; check; end

    task clear_mem; begin
        for (i=0;i<1024;i=i+1) begin
            rmem.mem[i] = 16'd0;
            dmem.mem[i] = 16'd0;
        end
    end endtask

    task set_word(input integer idx, input [15:0] val); begin
        rmem.mem[idx] = val;
        dmem.mem[idx] = val;
    end endtask

    initial begin
        clear_mem;
        // Program A: arithmetic, memory, branch, jump
        set_word(0, 16'h4105); // ADI R1,R0,5
        set_word(1, 16'h4207); // ADI R2,R0,7
        set_word(2, 16'hF6C0); // ADD R3,R1,R2
        set_word(3, 16'hFC1C); // WWD R3
        set_word(4, 16'h830A); // SWD R3,R0,10
        set_word(5, 16'h720A); // LWD R2,R0,10
        set_word(6, 16'h1B02); // BEQ R2,R3,2
        set_word(7, 16'h4163); // ADI R1,R0,99 (skipped)
        set_word(8, 16'hF81C); // WWD R2
        set_word(9, 16'h900B); // JMP 11
        set_word(10,16'h414D); // ADI R1,R0,77 (skipped)
        set_word(11,16'h5DF0); // ORI R1,R3,0xF0
        set_word(12,16'h62AB); // LHI R2,0xAB
        set_word(13,16'hF641); // SUB R1,R1,R2
        set_word(14,16'hF41C); // WWD R1
        set_word(15,16'hF01D); // HLT

        reset_n = 0;
        repeat(4) @(negedge clk);
        @(negedge clk); reset_n = 1;
        repeat(300) @(negedge clk);

        // Program B: R-type arithmetic/logic/shift and JAL
        @(negedge clk); reset_n = 0;
        clear_mem;
        set_word(0, 16'h4103); // ADI R1,R0,3
        set_word(1, 16'h4205); // ADI R2,R0,5
        set_word(2, 16'hF6C2); // AND R3,R1,R2
        set_word(3, 16'hFEC3); // ORR R3,R3,R2
        set_word(4, 16'hF444); // NOT R1
        set_word(5, 16'hF885); // TCP R2
        set_word(6, 16'hF446); // SHL R1
        set_word(7, 16'hF447); // SHR R1
        set_word(8, 16'hF41C); // WWD R1
        set_word(9, 16'hA00C); // JAL 12
        set_word(10,16'h4155); // ADI R1,R0,0x55 (skipped)
        set_word(11,16'h4166); // ADI R1,R0,0x66 (skipped)
        set_word(12,16'hFC1C); // WWD R3
        set_word(13,16'hF01D); // HLT
        repeat(4) @(negedge clk);
        @(negedge clk); reset_n = 1;
        repeat(250) @(negedge clk);

        // Program C: JRL and JPR
        @(negedge clk); reset_n = 0;
        clear_mem;
        set_word(0, 16'h4114); // ADI R1,R0,20
        set_word(1, 16'hF49A); // JRL R2,R1
        set_word(2, 16'h4177); // skipped
        set_word(20,16'h431E); // ADI R3,R0,30
        set_word(21,16'hF81C); // WWD R2
        set_word(22,16'hFC19); // JPR R3
        set_word(23,16'h4177); // skipped
        set_word(30,16'hF81C); // WWD R2
        set_word(31,16'hF01D); // HLT
        repeat(4) @(negedge clk);
        @(negedge clk); reset_n = 1;
        repeat(250) @(negedge clk);

        // Program D: RWD from input port
        @(negedge clk); reset_n = 0;
        clear_mem;
        set_word(0, 16'h4000); // ADI R1,R0,0
        set_word(1, 16'hF09B); // RWD R2 (func 27, rd=2)
        set_word(2, 16'hF81C); // WWD R2
        set_word(3, 16'hF01D); // HLT
        repeat(4) @(negedge clk);
        @(negedge clk); reset_n = 1;
        repeat(100) @(negedge clk);
        @(negedge clk); $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #5000000; $display("TIMEOUT"); $finish; end
endmodule
