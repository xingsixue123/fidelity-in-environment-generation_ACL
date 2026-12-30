`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

// Drives reset_n and the memory "ready" coin. The program uses only ADI, LHI,
// ORI, ADD, SUB, ORR, WWD, BEQ and JMP and ends in an endless JMP loop.
module stimulus_gen (
    input clk,
    output logic reset_n,
    output logic coin
);
    task automatic run(input int n, input int pct);
        repeat (n) begin
            @(posedge clk);
            coin <= ($urandom % 100 < pct);
        end
    endtask

    initial begin
        reset_n <= 1'b0; coin <= 1'b1;
        repeat (3) @(posedge clk);
        #2 reset_n = 1'b1;           // fetch of address 0 starts at once
        run(260, 100);               // whole program, memory always ready
        #2 reset_n = 1'b0;           // asynchronous reset in the JMP loop
        run(3, 100);
        #2 reset_n = 1'b1;
        run(400, 50);                // memory ready half of the time
        run(57, 70);
        #2 reset_n = 1'b0;           // reset in the middle of the program
        run(2, 30);
        #2 reset_n = 1'b1;
        run(700, 30);
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_readM;
        int errortime_readM;
        int errors_address;
        int errortime_address;
        int errors_num_inst;
        int errortime_num_inst;
        int errors_output_port;
        int errortime_output_port;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    // ---------------- program memory ----------------
    logic [15:0] MEM [0:255];

    function automatic logic [15:0] I(input logic [3:0] op, input logic [1:0] rs, input logic [1:0] rt, input logic [7:0] imm);
        return {op, rs, rt, imm};
    endfunction
    function automatic logic [15:0] R(input logic [1:0] rs, input logic [1:0] rt, input logic [1:0] rd, input logic [5:0] fn);
        return {4'd15, rs, rt, rd, fn};
    endfunction
    function automatic logic [15:0] J(input logic [11:0] t);
        return {4'd9, t};
    endfunction

    localparam [3:0] BEQ = 4'd1, ADI = 4'd4, ORI = 4'd5, LHI = 4'd6;
    localparam [5:0] F_ADD = 6'd0, F_SUB = 6'd1, F_ORR = 6'd3, F_WWD = 6'd28;

    initial begin
        for (int i = 0; i < 256; i++) MEM[i] = J(12'd43);   // never reached
        MEM[0]  = I(LHI, 2'd0, 2'd0, 8'h12);        // R0 = 0x1200
        MEM[1]  = I(ORI, 2'd0, 2'd0, 8'h34);        // R0 = 0x1234
        MEM[2]  = R(2'd0, 2'd0, 2'd0, F_WWD);       // out R0
        MEM[3]  = I(ADI, 2'd0, 2'd1, 8'hFF);        // R1 = R0 - 1
        MEM[4]  = R(2'd1, 2'd0, 2'd0, F_WWD);       // out R1
        MEM[5]  = R(2'd0, 2'd1, 2'd2, F_ADD);       // R2 = R0 + R1
        MEM[6]  = R(2'd2, 2'd0, 2'd0, F_WWD);
        MEM[7]  = R(2'd1, 2'd0, 2'd3, F_SUB);       // R3 = R1 - R0 = 0xFFFF
        MEM[8]  = R(2'd3, 2'd0, 2'd0, F_WWD);
        MEM[9]  = R(2'd3, 2'd0, 2'd3, F_ORR);       // R3 = R3 | R0
        MEM[10] = I(LHI, 2'd0, 2'd2, 8'h80);        // R2 = 0x8000
        MEM[11] = I(ORI, 2'd2, 2'd2, 8'h7F);        // R2 = 0x807F
        MEM[12] = R(2'd2, 2'd2, 2'd3, F_ADD);       // R3 = 0x00FE (wraps)
        MEM[13] = R(2'd3, 2'd0, 2'd0, F_WWD);
        MEM[14] = I(ADI, 2'd1, 2'd1, 8'h80);        // R1 = R1 - 128
        MEM[15] = R(2'd1, 2'd0, 2'd0, F_WWD);
        MEM[16] = I(BEQ, 2'd0, 2'd1, 8'd5);         // not taken
        MEM[17] = I(ADI, 2'd0, 2'd2, 8'd0);         // R2 = R0
        MEM[18] = I(BEQ, 2'd0, 2'd2, 8'd3);         // taken -> 21
        MEM[19] = R(2'd3, 2'd0, 2'd0, F_WWD);       // skipped
        MEM[20] = R(2'd3, 2'd0, 2'd0, F_WWD);       // skipped
        MEM[21] = I(LHI, 2'd0, 2'd1, 8'h00);        // R1 = 0
        MEM[22] = I(ADI, 2'd1, 2'd1, 8'd5);         // R1 = 5
        MEM[23] = I(LHI, 2'd0, 2'd3, 8'h00);        // R3 = 0
        MEM[24] = I(ADI, 2'd1, 2'd1, 8'hFF);        // loop: R1 = R1 - 1
        MEM[25] = R(2'd1, 2'd1, 2'd2, F_ORR);       // R2 = R1
        MEM[26] = R(2'd2, 2'd0, 2'd0, F_WWD);
        MEM[27] = I(BEQ, 2'd1, 2'd3, 8'd3);         // R1 == 0 -> 30
        MEM[28] = J(12'd24);
        MEM[29] = R(2'd0, 2'd0, 2'd0, F_WWD);       // never
        MEM[30] = I(ADI, 2'd0, 2'd0, 8'h7F);        // R0 = R0 + 127
        MEM[31] = R(2'd0, 2'd0, 2'd0, F_WWD);
        MEM[32] = I(LHI, 2'd0, 2'd2, 8'h00);        // R2 = 0
        MEM[33] = I(ADI, 2'd2, 2'd2, 8'd3);         // R2 = 3
        MEM[34] = I(ADI, 2'd2, 2'd2, 8'hFF);        // loop: R2 = R2 - 1
        MEM[35] = R(2'd2, 2'd0, 2'd0, F_WWD);
        MEM[36] = I(BEQ, 2'd2, 2'd3, 8'd2);         // R2 == 0 -> 38
        MEM[37] = I(BEQ, 2'd3, 2'd3, 8'hFD);        // always taken -> 34 (backward)
        MEM[38] = J(12'd40);
        MEM[39] = R(2'd0, 2'd0, 2'd0, F_WWD);       // never
        MEM[40] = I(ADI, 2'd0, 2'd1, 8'h40);        // R1 = R0 + 64
        MEM[41] = R(2'd3, 2'd1, 2'd2, F_SUB);       // R2 = 0 - R1
        MEM[42] = R(2'd2, 2'd0, 2'd0, F_WWD);
        MEM[43] = J(12'd43);                        // endless loop
    end

    // ---------------- signals ----------------
    logic reset_n;
    logic coin;

    logic        readM_ref, readM_dut;
    logic [15:0] address_ref, address_dut;
    logic [15:0] num_inst_ref, num_inst_dut;
    logic [15:0] output_port_ref, output_port_dut;

    // Lockstep memory: answers the reference's fetch; the design sees the same
    // answer (or, only if the reference is not requesting, its own request).
    wire ref_req = (readM_ref === 1'b1);
    wire dut_req = (readM_dut === 1'b1);
    wire inputReady_ref = coin & ref_req;
    wire inputReady_dut = coin & (ref_req | dut_req);
    wire [15:0] addr_for_dut = ref_req ? address_ref : address_dut;
    wire [15:0] data_ref = inputReady_ref ? MEM[address_ref[7:0]]  : 16'bz;
    wire [15:0] data_dut = inputReady_dut ? MEM[addr_for_dut[7:0]] : 16'bz;

    wire match_readM       = (readM_ref    === (readM_ref    ^ readM_dut    ^ readM_ref));
    wire match_address     = (address_ref  === (address_ref  ^ address_dut  ^ address_ref));
    wire match_num_inst    = (num_inst_ref === (num_inst_ref ^ num_inst_dut ^ num_inst_ref));
    wire match_output_port = (output_port_ref === 16'bz) ? (output_port_dut === 16'bz)
                           : (output_port_ref === (output_port_ref ^ output_port_dut ^ output_port_ref));
    wire tb_match = match_readM & match_address & match_num_inst & match_output_port;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk,
        .reset_n,
        .coin );

    RefModule good1 (
        .readM(readM_ref),
        .address(address_ref),
        .data(data_ref),
        .inputReady(inputReady_ref),
        .reset_n,
        .clk,
        .num_inst(num_inst_ref),
        .output_port(output_port_ref) );

    TopModule top_module1 (
        .readM(readM_dut),
        .address(address_dut),
        .data(data_dut),
        .inputReady(inputReady_dut),
        .reset_n,
        .clk,
        .num_inst(num_inst_dut),
        .output_port(output_port_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_readM) begin
            if (stats1.errors_readM == 0) stats1.errortime_readM = $time;
            stats1.errors_readM = stats1.errors_readM + 1'b1;
        end
        if (!match_address) begin
            if (stats1.errors_address == 0) stats1.errortime_address = $time;
            stats1.errors_address = stats1.errors_address + 1'b1;
        end
        if (!match_num_inst) begin
            if (stats1.errors_num_inst == 0) stats1.errortime_num_inst = $time;
            stats1.errors_num_inst = stats1.errors_num_inst + 1'b1;
        end
        if (!match_output_port) begin
            if (stats1.errors_output_port == 0) stats1.errortime_output_port = $time;
            stats1.errors_output_port = stats1.errors_output_port + 1'b1;
        end
    end

    final begin
        if (stats1.errors_readM) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "readM", stats1.errors_readM, stats1.errortime_readM);
        else $display("Hint: Output '%s' has no mismatches.", "readM");
        if (stats1.errors_address) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "address", stats1.errors_address, stats1.errortime_address);
        else $display("Hint: Output '%s' has no mismatches.", "address");
        if (stats1.errors_num_inst) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "num_inst", stats1.errors_num_inst, stats1.errortime_num_inst);
        else $display("Hint: Output '%s' has no mismatches.", "num_inst");
        if (stats1.errors_output_port) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "output_port", stats1.errors_output_port, stats1.errortime_output_port);
        else $display("Hint: Output '%s' has no mismatches.", "output_port");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
