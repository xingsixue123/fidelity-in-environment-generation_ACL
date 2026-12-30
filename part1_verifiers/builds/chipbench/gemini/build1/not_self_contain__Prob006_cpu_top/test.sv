`timescale 1 ps/1 ps

module tb();
    logic        clk = 0;
    logic        reset_n;

    logic        readM_ref, readM_dut;
    logic [15:0] address_ref, address_dut;
    wire  [15:0] data_ref, data_dut;
    logic [15:0] num_inst_ref, num_inst_dut;
    logic [15:0] output_port_ref, output_port_dut;

    logic [15:0] rom [0:63];
    int          wait_tab [0:7];
    int          wait_cnt = 0;
    int          fetch_idx = 0;
    logic        prev_readM = 1'b0;

    always #5 clk = ~clk;

    // Memory handshake synchronized to reference fetch cycles (with deterministic wait states)
    wire inputReady = reset_n && readM_ref && (wait_cnt == 0);

    assign data_ref = inputReady ? rom[address_ref[5:0]] : 16'bz;
    assign data_dut = inputReady ? rom[address_ref[5:0]] : 16'bz;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            wait_cnt   <= 0;
            fetch_idx  <= 0;
            prev_readM <= 1'b0;
        end else begin
            prev_readM <= readM_ref;
            if (readM_ref && wait_cnt > 0) begin
                wait_cnt <= wait_cnt - 1;
            end else if (!readM_ref) begin
                // Prepare wait cycles for the upcoming fetch
                fetch_idx <= fetch_idx + 1;
                wait_cnt  <= wait_tab[fetch_idx & 7];
            end
        end
    end

    RefModule good1 (
        .readM       (readM_ref),
        .address     (address_ref),
        .data        (data_ref),
        .inputReady  (inputReady),
        .reset_n     (reset_n),
        .clk         (clk),
        .num_inst    (num_inst_ref),
        .output_port (output_port_ref)
    );

    TopModule top_module1 (
        .readM       (readM_dut),
        .address     (address_dut),
        .data        (data_dut),
        .inputReady  (inputReady),
        .reset_n     (reset_n),
        .clk         (clk),
        .num_inst    (num_inst_dut),
        .output_port (output_port_dut)
    );

    // Note: output_port is expected to be 16'bz outside WWD execute cycle, so compare with === directly!
    wire readM_ok   = (readM_ref === (readM_ref ^ readM_dut ^ readM_ref));
    wire addr_ok    = (address_ref === (address_ref ^ address_dut ^ address_ref));
    wire ninst_ok   = (num_inst_ref === (num_inst_ref ^ num_inst_dut ^ num_inst_ref));
    wire outport_ok = (output_port_dut === output_port_ref);
    wire tb_match   = readM_ok && addr_ok && ninst_ok && outport_ok;

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 15) begin
                    $display("Mismatch at time %0t: reset_n=%b inRdy=%b ref=(rM=%b addr=%h ni=%0d out=%h) dut=(rM=%b addr=%h ni=%0d out=%h)",
                             $time, reset_n, inputReady,
                             readM_ref, address_ref, num_inst_ref, output_port_ref,
                             readM_dut, address_dut, num_inst_dut, output_port_dut);
                end
                errors++;
            end
        end
    end

    function automatic logic [15:0] r_inst(input [1:0] rs, input [1:0] rt, input [1:0] rd, input [5:0] fn);
        r_inst = {4'd15, rs, rt, rd, fn};
    endfunction

    function automatic logic [15:0] i_inst(input [3:0] op, input [1:0] rs, input [1:0] rt, input [7:0] imm);
        i_inst = {op, rs, rt, imm};
    endfunction

    function automatic logic [15:0] j_inst(input [3:0] op, input [11:0] tgt);
        j_inst = {op, tgt};
    endfunction

    initial begin
        int k;
        for (k = 0; k < 64; k++) rom[k] = 16'h0000;

        wait_tab[0] = 0; wait_tab[1] = 1; wait_tab[2] = 0; wait_tab[3] = 2;
        wait_tab[4] = 0; wait_tab[5] = 0; wait_tab[6] = 3; wait_tab[7] = 1;

        // Program exercising LHI, ORI, ADI (pos/neg), ADD, SUB, AND, ORR, NOT, TCP, SHL, SHR,
        // WWD, BEQ (taken/not), BNE (taken/not + backward loop), BGZ (taken/not), BLZ, JMP
        rom[0]  = i_inst(4'd6, 2'd0, 2'd0, 8'h12);      // LHI R0 <- 0x1200
        rom[1]  = i_inst(4'd5, 2'd0, 2'd0, 8'h34);      // ORI R0 <- 0x1234 (imm[7]=0)
        rom[2]  = r_inst(2'd0, 2'd0, 2'd0, 6'd28);      // WWD R0 (0x1234)
        rom[3]  = i_inst(4'd4, 2'd0, 2'd1, 8'h05);      // ADI R1 <- R0 + 5 = 0x1239
        rom[4]  = r_inst(2'd1, 2'd0, 2'd0, 6'd28);      // WWD R1 (0x1239)
        rom[5]  = i_inst(4'd4, 2'd1, 2'd2, 8'hF6);      // ADI R2 <- R1 - 10 = 0x122F
        rom[6]  = r_inst(2'd2, 2'd0, 2'd0, 6'd28);      // WWD R2 (0x122F)
        rom[7]  = r_inst(2'd0, 2'd1, 2'd3, 6'd0);       // ADD R3 <- R0 + R1 = 0x246D
        rom[8]  = r_inst(2'd3, 2'd0, 2'd0, 6'd28);      // WWD R3 (0x246D)
        rom[9]  = r_inst(2'd3, 2'd2, 2'd3, 6'd1);       // SUB R3 <- R3 - R2 = 0x123E
        rom[10] = r_inst(2'd3, 2'd0, 2'd0, 6'd28);      // WWD R3 (0x123E)
        rom[11] = r_inst(2'd0, 2'd1, 2'd2, 6'd2);       // AND R2 <- R0 & R1 = 0x1230
        rom[12] = r_inst(2'd2, 2'd0, 2'd0, 6'd28);      // WWD R2 (0x1230)
        rom[13] = r_inst(2'd0, 2'd1, 2'd2, 6'd3);       // ORR R2 <- R0 | R1 = 0x123D
        rom[14] = r_inst(2'd2, 2'd0, 2'd0, 6'd28);      // WWD R2 (0x123D)
        rom[15] = r_inst(2'd0, 2'd0, 2'd2, 6'd4);       // NOT R2 <- ~R0 = 0xEDCB
        rom[16] = r_inst(2'd2, 2'd0, 2'd0, 6'd28);      // WWD R2 (0xEDCB)
        rom[17] = r_inst(2'd0, 2'd0, 2'd2, 6'd5);       // TCP R2 <- -R0 = 0xEDCC
        rom[18] = r_inst(2'd2, 2'd0, 2'd0, 6'd28);      // WWD R2 (0xEDCC)
        rom[19] = r_inst(2'd0, 2'd0, 2'd2, 6'd6);       // SHL R2 <- R0 << 1 = 0x2468
        rom[20] = r_inst(2'd2, 2'd0, 2'd0, 6'd28);      // WWD R2 (0x2468)
        rom[21] = r_inst(2'd2, 2'd0, 2'd2, 6'd7);       // SHR R2 <- R2 >>> 1 = 0x1234
        rom[22] = r_inst(2'd2, 2'd0, 2'd0, 6'd28);      // WWD R2 (0x1234)
        rom[23] = r_inst(2'd0, 2'd0, 2'd2, 6'd5);       // TCP R2 <- 0xEDCC (negative)
        rom[24] = r_inst(2'd2, 2'd0, 2'd2, 6'd7);       // SHR R2 <- 0xF6E6 (arithmetic shift)
        rom[25] = r_inst(2'd2, 2'd0, 2'd0, 6'd28);      // WWD R2 (0xF6E6)
        rom[26] = i_inst(4'd1, 2'd0, 2'd1, 8'd5);       // BEQ R0, R1, +5 (not taken)
        rom[27] = i_inst(4'd1, 2'd0, 2'd0, 8'd2);       // BEQ R0, R0, +2 (taken -> 29)
        rom[28] = r_inst(2'd1, 2'd0, 2'd0, 6'd28);      // SKIPPED
        rom[29] = i_inst(4'd0, 2'd0, 2'd0, 8'd5);       // BNE R0, R0, +5 (not taken)
        rom[30] = i_inst(4'd0, 2'd0, 2'd1, 8'd2);       // BNE R0, R1, +2 (taken -> 32)
        rom[31] = r_inst(2'd1, 2'd0, 2'd0, 6'd28);      // SKIPPED
        rom[32] = r_inst(2'd0, 2'd0, 2'd2, 6'd1);       // SUB R2 <- 0
        rom[33] = i_inst(4'd4, 2'd2, 2'd3, 8'd3);       // ADI R3 <- 3
        rom[34] = i_inst(4'd4, 2'd2, 2'd2, 8'd1);       // ADI R2 <- R2 + 1 (loop: 1, 2, 3)
        rom[35] = r_inst(2'd2, 2'd0, 2'd0, 6'd28);      // WWD R2
        rom[36] = i_inst(4'd0, 2'd2, 2'd3, 8'hFE);      // BNE R2, R3, -2 (loop to 34)
        rom[37] = i_inst(4'd2, 2'd3, 2'd0, 8'd2);       // BGZ R3, +2 (taken -> 39)
        rom[38] = r_inst(2'd1, 2'd0, 2'd0, 6'd28);      // SKIPPED
        rom[39] = r_inst(2'd0, 2'd0, 2'd2, 6'd1);       // SUB R2 <- 0
        rom[40] = i_inst(4'd2, 2'd2, 2'd0, 8'd5);       // BGZ R2, +5 (not taken)
        rom[41] = i_inst(4'd3, 2'd2, 2'd0, 8'd5);       // BLZ R2, +5 (not taken)
        rom[42] = j_inst(4'd9, 12'd45);                 // JMP 45
        rom[43] = r_inst(2'd1, 2'd0, 2'd0, 6'd28);      // SKIPPED
        rom[44] = r_inst(2'd1, 2'd0, 2'd0, 6'd28);      // SKIPPED
        rom[45] = i_inst(4'd4, 2'd2, 2'd2, 8'h2A);      // ADI R2 <- 0x002A
        rom[46] = r_inst(2'd2, 2'd0, 2'd0, 6'd28);      // WWD R2 (0x002A)
        rom[47] = j_inst(4'd9, 12'd47);                 // JMP 47 (end)

        // Start with async reset active
        reset_n = 1'b1;
        #1;
        reset_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        // Release reset away from posedge: readM MUST go 1 immediately before first posedge!
        #1;
        reset_n = 1'b1;

        // Run full program (enough cycles to reach PC=47 with wait states)
        repeat (160) @(posedge clk);

        // Mid-run async reset between edges (checks immediate PC=0, num_inst=0, readM=0, output_port=16'bz)
        @(negedge clk);
        #1;
        reset_n = 1'b0;
        @(posedge clk);
        @(negedge clk);
        #1;
        reset_n = 1'b1;

        // Run first ~40 cycles again after reset to verify clean restart from PC=0
        repeat (50) @(posedge clk);
        #4;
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
