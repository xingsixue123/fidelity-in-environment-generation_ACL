`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg reset_n;
    reg inputReady;
    wire readM_r, readM_d;
    wire [15:0] address_r, address_d;
    wire [15:0] num_inst_r, num_inst_d;
    wire [15:0] output_port_r, output_port_d;
    wire [15:0] data;
    reg [15:0] mem [0:65535];
    integer errors=0, samples=0, i;
    reg checking=0;
    reg phase2=0;
    reg [15:0] last_ref=0, last_dut=0;

    RefModule refmod(.readM(readM_r), .address(address_r), .data(data), .inputReady(inputReady),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_r), .output_port(output_port_r));
    TopModule dut(.readM(readM_d), .address(address_d), .data(data), .inputReady(inputReady),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_d), .output_port(output_port_d));

    // The reference drives the external memory during fetch and loads.  Stores
    // are driven by the CPU under test (and by the reference) onto the same bus.
    wire any_read = readM_r | readM_d;
    wire [15:0] read_addr = readM_r ? address_r : address_d;
    assign data = any_read ? mem[read_addr] : 16'bz;

    always @(posedge clk) begin
        if (!readM_r && !readM_d && data !== 16'bz) mem[address_r] <= data;
    end

    task check; begin
        samples = samples + 1;
        if ({readM_d,address_d,num_inst_d,output_port_d,data} !==
            {readM_r,address_r,num_inst_r,output_port_r,data}) begin
            if (errors < 5) $display("MISMATCH at %0t: ref rm=%b ad=%h ni=%h op=%h data=%h dut rm=%b ad=%h ni=%h op=%h data=%h",
                $time, readM_r,address_r,num_inst_r,output_port_r,data,
                readM_d,address_d,num_inst_d,output_port_d,data);
            errors = errors + 1;
        end
    end endtask

    always @(posedge clk) begin #1; if (checking) check; end
    always @(posedge clk) begin #1;
        if (phase2) begin
            if (output_port_r !== 16'bz) last_ref = output_port_r;
            if (output_port_d !== 16'bz) last_dut = output_port_d;
        end
    end

    initial begin
        for (i=0;i<65536;i=i+1) mem[i] = 16'hF01D; // HLT fill
        mem[0]  = {4'd4, 2'd0, 2'd0, 8'd5};       // ADI r0 = 5
        mem[1]  = {4'd4, 2'd0, 2'd1, 8'd3};       // ADI r1 = r0 + 3
        mem[2]  = {4'd5, 2'd1, 2'd2, 8'h10};      // ORI r2 = r1 | 0x10
        mem[3]  = {4'd6, 2'd0, 2'd3, 8'hAB};      // LHI r3 = 0xAB00
        mem[4]  = {4'hF, 2'd2, 2'd1, 2'd3, 6'd0}; // ADD r3 = r2 + r1
        mem[5]  = {4'hF, 2'd3, 2'd0, 2'd3, 6'd1}; // SUB r3 = r3 - r0
        mem[6]  = {4'hF, 2'd3, 2'd1, 2'd2, 6'd2}; // AND r2 = r3 & r1
        mem[7]  = {4'hF, 2'd2, 2'd0, 2'd2, 6'd3}; // ORR r2 = r2 | r0
        mem[8]  = {4'hF, 2'd2, 2'd0, 2'd2, 6'd4}; // NOT r2
        mem[9]  = {4'hF, 2'd2, 2'd0, 2'd2, 6'd5}; // TCP r2
        mem[10] = {4'hF, 2'd2, 2'd0, 2'd2, 6'd6}; // SHL r2
        mem[11] = {4'hF, 2'd2, 2'd0, 2'd2, 6'd7}; // SHR r2
        mem[12] = {4'd8, 2'd0, 2'd1, 8'h40};      // SWD r1 -> mem[0x40]
        mem[13] = {4'd0, 2'd0, 2'd1, 8'd2};       // BNE r0,r1,+2
        mem[14] = {4'd4, 2'd0, 2'd0, 8'd100};     // skipped
        mem[15] = {4'd1, 2'd0, 2'd0, 8'd2};       // BEQ r0,r0,+2
        mem[16] = {4'd4, 2'd0, 2'd0, 8'd1};       // skipped
        mem[17] = {4'd2, 2'd0, 2'd0, 8'd2};       // BGZ r0,+2
        mem[18] = {4'd4, 2'd0, 2'd0, 8'd2};       // skipped
        mem[19] = {4'd3, 2'd1, 2'd0, 8'd2};       // BLZ r1,+2 (not taken)
        mem[20] = {4'd4, 2'd2, 2'd2, 8'd1};       // ADI r2 = r2 + 1
        mem[21] = {4'd9, 12'd25};                 // JMP 25
        mem[22] = {4'd4, 2'd0, 2'd0, 8'd1};       // skipped
        mem[23] = {4'd4, 2'd0, 2'd0, 8'd1};       // skipped
        mem[24] = {4'd4, 2'd0, 2'd0, 8'd1};       // skipped
        mem[25] = {4'hF, 2'd3, 2'd0, 2'd0, 6'd28}; // WWD r3
        mem[26] = {4'd10, 12'd31};                // JAL 31, link r3=27
        mem[27] = {4'd9, 12'd35};                 // JMP 35
        mem[28] = 16'hF01D;
        mem[29] = 16'hF01D;
        mem[30] = {4'hF, 2'd3, 2'd0, 2'd0, 6'd25}; // JPR r3 -> 27
        mem[31] = {4'd4, 2'd1, 2'd1, 8'd1};       // ADI r1 = r1 + 1
        mem[32] = {4'd4, 2'd1, 2'd1, 8'd1};       // ADI r1 = r1 + 1
        mem[33] = {4'd9, 12'd30};                 // JMP 30
        mem[34] = 16'hF01D;
        mem[35] = {4'd6, 2'd0, 2'd0, 8'h00};      // LHI r0 = 0
        mem[36] = {4'd4, 2'd0, 2'd0, 8'd40};      // ADI r0 = 40
        mem[37] = {4'hF, 2'd0, 2'd0, 2'd3, 6'd26}; // JRL r0, link r3=38
        mem[38] = 16'hF01D;
        mem[39] = 16'hF01D;
        mem[40] = 16'hF01D;                       // HLT
        mem[16'h40] = 16'hBEEF;                   // store target (unused in this phase)

        reset_n=0; inputReady=1;
        repeat(3) @(negedge clk);
        @(negedge clk); reset_n=1; checking=1;
        repeat(300) @(negedge clk);
        // Asynchronous reset assertion must immediately clear the visible state.
        reset_n=0; #1; check;
        // Second phase: verify load-after-store functionality.  Cycle timing
        // around the extra write-back cycle is implementation dependent, so
        // compare the last value emitted on output_port instead.
        checking=0; phase2=1;
        repeat(2) @(negedge clk);
        mem[0] = {4'd6, 2'd0, 2'd1, 8'h00};       // LHI r1 = 0
        mem[1] = {4'd4, 2'd1, 2'd1, 8'd64};       // ADI r1 = 0x40
        mem[2] = {4'd7, 2'd1, 2'd2, 8'h00};       // LWD r2 = mem[0x40]
        mem[3] = {4'hF, 2'd2, 2'd0, 2'd0, 6'd28}; // WWD r2
        mem[4] = 16'hF01D;                        // HLT
        mem[16'h40] = 16'h1234;
        @(negedge clk); reset_n=1;
        repeat(80) @(negedge clk);
        #1;
        if (last_ref !== last_dut) begin
            if (errors < 5) $display("PHASE2 MISMATCH: ref output_port=%h dut output_port=%h", last_ref, last_dut);
            errors = errors + 1;
        end
        samples = samples + 1;
        repeat(2) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
