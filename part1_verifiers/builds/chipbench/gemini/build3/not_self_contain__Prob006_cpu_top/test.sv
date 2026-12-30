`timescale 1ps/1ps

module tb;
    reg         clk;
    reg         reset_n;
    reg         inputReady;

    wire        readM_ref;
    wire [15:0] address_ref;
    wire [15:0] data_ref;
    wire [15:0] num_inst_ref;
    wire [15:0] output_port_ref;

    wire        readM_dut;
    wire [15:0] address_dut;
    wire [15:0] data_dut;
    wire [15:0] num_inst_dut;
    wire [15:0] output_port_dut;

    reg [15:0] mem [0:63];

    integer total_samples;
    integer mismatches;
    integer cyc;
    integer wait_rem;
    integer fetch_idx;
    integer i;
    reg     mem_en;

    // Separate tri-state buses so RefModule and TopModule never contend
    assign data_ref = (readM_ref && inputReady) ? mem[address_ref[5:0]] : 16'bz;
    assign data_dut = (readM_dut && inputReady) ? mem[address_dut[5:0]] : 16'bz;

    RefModule u_ref (
        .readM       (readM_ref),
        .address     (address_ref),
        .data        (data_ref),
        .inputReady  (inputReady),
        .reset_n     (reset_n),
        .clk         (clk),
        .num_inst    (num_inst_ref),
        .output_port (output_port_ref)
    );

    TopModule u_dut (
        .readM       (readM_dut),
        .address     (address_dut),
        .data        (data_dut),
        .inputReady  (inputReady),
        .reset_n     (reset_n),
        .clk         (clk),
        .num_inst    (num_inst_dut),
        .output_port (output_port_dut)
    );

    initial begin
        clk = 1'b0;
        forever #5 clk = ~clk;
    end

    initial begin
        #500000;
        $display("TIMEOUT");
        $finish;
    end

    // Instruction encoding helpers
    function [15:0] enc_r(input [1:0] rs, input [1:0] rt, input [1:0] rd, input [5:0] fn);
        begin
            enc_r = {4'd15, rs, rt, rd, fn};
        end
    endfunction

    function [15:0] enc_i(input [3:0] op, input [1:0] rs, input [1:0] rt, input [7:0] imm);
        begin
            enc_i = {op, rs, rt, imm};
        end
    endfunction

    function [15:0] enc_j(input [3:0] op, input [11:0] target);
        begin
            enc_j = {op, target};
        end
    endfunction

    // Wait-state schedule: mix of 0, 1, 2, and 3 wait cycles per instruction fetch
    function integer get_wait_cycles(input integer idx);
        begin
            case (idx % 7)
                0: get_wait_cycles = 0;
                1: get_wait_cycles = 1;
                2: get_wait_cycles = 0;
                3: get_wait_cycles = 2;
                4: get_wait_cycles = 0;
                5: get_wait_cycles = 3;
                default: get_wait_cycles = 1;
            endcase
        end
    endfunction

    task automatic check;
        reg err;
        begin
            total_samples = total_samples + 1;
            err = 1'b0;
            if (readM_ref    !== (readM_ref    ^ readM_dut    ^ readM_ref))    err = 1'b1;
            if (address_ref  !== (address_ref  ^ address_dut  ^ address_ref))  err = 1'b1;
            if (num_inst_ref !== (num_inst_ref ^ num_inst_dut ^ num_inst_ref)) err = 1'b1;
            // Direct 4-state equality for tri-state output_port
            if (output_port_ref !== output_port_dut)                           err = 1'b1;
            if (err) begin
                if (mismatches < 25)
                    $display("Mismatch at %0t: rst=%b rdy=%b | ref={readM=%b addr=%h num=%0d out=%h} dut={readM=%b addr=%h num=%0d out=%h}",
                             $time, reset_n, inputReady,
                             readM_ref, address_ref, num_inst_ref, output_port_ref,
                             readM_dut, address_dut, num_inst_dut, output_port_dut);
                mismatches = mismatches + 1;
            end
        end
    endtask

    // Drive inputReady at negedge clk based on readM_ref (clean setup/hold, zero combinational loops)
    always @(negedge clk) begin
        if (!reset_n || !mem_en) begin
            inputReady <= 1'b0;
            wait_rem   <= -1;
        end else if (readM_ref) begin
            if (wait_rem < 0) begin
                // New fetch started
                if (get_wait_cycles(fetch_idx) == 0) begin
                    inputReady <= 1'b1;
                    wait_rem   <= 0;
                end else begin
                    inputReady <= 1'b0;
                    wait_rem   <= get_wait_cycles(fetch_idx);
                end
                fetch_idx <= fetch_idx + 1;
            end else if (wait_rem > 1) begin
                inputReady <= 1'b0;
                wait_rem   <= wait_rem - 1;
            end else begin
                inputReady <= 1'b1;
                wait_rem   <= 0;
            end
        end else begin
            inputReady <= 1'b0;
            wait_rem   <= -1;
        end
    end

    initial begin
        total_samples = 0;
        mismatches    = 0;
        fetch_idx     = 0;
        wait_rem      = -1;
        mem_en        = 1'b0;

        // Initialize ROM with safe NOP-like JMP self at unused addresses
        for (i = 0; i < 64; i = i + 1) begin
            mem[i] = enc_j(4'd9, i[11:0]);
        end

        // Comprehensive test program covering ADI, ORI, LHI, ADD, SUB, AND, ORR, NOT, TCP,
        // SHL, SHR (pos & neg), BEQ (not-taken & taken), BGZ (taken & not-taken),
        // BNE (negative-offset loop), JMP, and WWD.
        // Avoids LWD/SWD, avoids imm[5:0]==28 on I-type, uses imm[7]==0 on ORI, avoids negative rs on BGZ/BLZ.
        mem[0]  = enc_i(4'd4, 2'd0, 2'd1, 8'h25);        // ADI r1 = r0 + 0x25 = 0x0025
        mem[1]  = enc_r(2'd1, 2'd0, 2'd0, 6'd28);        // WWD r1 -> 0x0025
        mem[2]  = enc_i(4'd4, 2'd1, 2'd2, 8'hF0);        // ADI r2 = r1 + (-16) = 0x0015
        mem[3]  = enc_r(2'd2, 2'd0, 2'd0, 6'd28);        // WWD r2 -> 0x0015
        mem[4]  = enc_i(4'd6, 2'd0, 2'd3, 8'hAB);        // LHI r3 = 0xAB00
        mem[5]  = enc_i(4'd5, 2'd3, 2'd3, 8'h4D);        // ORI r3 = r3 | 0x004D = 0xAB4D
        mem[6]  = enc_r(2'd3, 2'd0, 2'd0, 6'd28);        // WWD r3 -> 0xAB4D
        mem[7]  = enc_r(2'd1, 2'd2, 2'd0, 6'd0);         // ADD r0 = r1 + r2 = 0x003A
        mem[8]  = enc_r(2'd0, 2'd0, 2'd0, 6'd28);        // WWD r0 -> 0x003A
        mem[9]  = enc_r(2'd2, 2'd1, 2'd0, 6'd1);         // SUB r0 = r2 - r1 = 0xFFF0
        mem[10] = enc_r(2'd0, 2'd0, 2'd0, 6'd28);        // WWD r0 -> 0xFFF0
        mem[11] = enc_r(2'd3, 2'd1, 2'd0, 6'd2);         // AND r0 = r3 & r1 = 0x0005
        mem[12] = enc_r(2'd0, 2'd0, 2'd0, 6'd28);        // WWD r0 -> 0x0005
        mem[13] = enc_r(2'd1, 2'd2, 2'd0, 6'd3);         // ORR r0 = r1 | r2 = 0x0035
        mem[14] = enc_r(2'd0, 2'd0, 2'd0, 6'd28);        // WWD r0 -> 0x0035
        mem[15] = enc_r(2'd3, 2'd0, 2'd0, 6'd4);         // NOT r0 = ~r3 = 0x54B2
        mem[16] = enc_r(2'd0, 2'd0, 2'd0, 6'd28);        // WWD r0 -> 0x54B2
        mem[17] = enc_r(2'd1, 2'd0, 2'd0, 6'd5);         // TCP r0 = -r1 = 0xFFDB
        mem[18] = enc_r(2'd0, 2'd0, 2'd0, 6'd28);        // WWD r0 -> 0xFFDB
        mem[19] = enc_r(2'd3, 2'd0, 2'd0, 6'd6);         // SHL r0 = r3 << 1 = 0x569A
        mem[20] = enc_r(2'd0, 2'd0, 2'd0, 6'd28);        // WWD r0 -> 0x569A
        mem[21] = enc_r(2'd3, 2'd0, 2'd0, 6'd7);         // SHR r0 = r3 >>> 1 = 0xD5A6 (neg)
        mem[22] = enc_r(2'd0, 2'd0, 2'd0, 6'd28);        // WWD r0 -> 0xD5A6
        mem[23] = enc_r(2'd1, 2'd0, 2'd0, 6'd7);         // SHR r0 = r1 >>> 1 = 0x0012 (pos)
        mem[24] = enc_r(2'd0, 2'd0, 2'd0, 6'd28);        // WWD r0 -> 0x0012

        // BEQ not-taken and taken
        mem[25] = enc_i(4'd1, 2'd1, 2'd2, 8'd3);         // BEQ r1==r2 (false) -> PC=26
        mem[26] = enc_i(4'd4, 2'd0, 2'd0, 8'd1);         // ADI r0 = r0 + 1 = 0x0013
        mem[27] = enc_r(2'd0, 2'd0, 2'd0, 6'd28);        // WWD r0 -> 0x0013
        mem[28] = enc_i(4'd1, 2'd1, 2'd1, 8'd2);         // BEQ r1==r1 (true) -> PC=30
        mem[29] = enc_i(4'd4, 2'd0, 2'd0, 8'h7F);        // SKIPPED
        mem[30] = enc_r(2'd0, 2'd0, 2'd0, 6'd28);        // WWD r0 -> 0x0013

        // BGZ taken (r1 > 0) and not-taken (r2 == 0)
        mem[31] = enc_i(4'd2, 2'd1, 2'd0, 8'd2);         // BGZ r1 > 0 (true) -> PC=33
        mem[32] = enc_i(4'd4, 2'd0, 2'd0, 8'h7E);        // SKIPPED
        mem[33] = enc_r(2'd2, 2'd2, 2'd2, 6'd1);         // SUB r2 = r2 - r2 = 0x0000
        mem[34] = enc_i(4'd2, 2'd2, 2'd0, 8'd3);         // BGZ r2 > 0 (false) -> PC=35
        mem[35] = enc_i(4'd4, 2'd0, 2'd0, 8'd2);         // ADI r0 = r0 + 2 = 0x0015
        mem[36] = enc_r(2'd0, 2'd0, 2'd0, 6'd28);        // WWD r0 -> 0x0015

        // BNE negative-offset loop: sum 4 + 3 + 2 + 1 = 10 (0x000A)
        mem[37] = enc_i(4'd4, 2'd2, 2'd1, 8'd4);         // ADI r1 = 0 + 4 = 4
        mem[38] = enc_i(4'd4, 2'd2, 2'd3, 8'd0);         // ADI r3 = 0 + 0 = 0
        mem[39] = enc_r(2'd3, 2'd1, 2'd3, 6'd0);         // ADD r3 = r3 + r1
        mem[40] = enc_r(2'd3, 2'd0, 2'd0, 6'd28);        // WWD r3 -> 4, 7, 9, 10
        mem[41] = enc_i(4'd4, 2'd1, 2'd1, 8'hFF);        // ADI r1 = r1 - 1
        mem[42] = enc_i(4'd0, 2'd1, 2'd2, 8'hFD);        // BNE r1!=r2(0) -> PC = 42 - 3 = 39
        mem[43] = enc_r(2'd1, 2'd0, 2'd0, 6'd28);        // WWD r1 -> 0x0000

        // JMP forward
        mem[44] = enc_j(4'd9, 12'd50);                   // JMP -> PC=50
        mem[45] = enc_i(4'd4, 2'd3, 2'd3, 8'h55);        // SKIPPED
        mem[46] = enc_r(2'd3, 2'd0, 2'd0, 6'd28);        // SKIPPED
        mem[50] = enc_r(2'd3, 2'd0, 2'd3, 6'd0);         // ADD r3 = 0x000A + 0x0015 = 0x001F
        mem[51] = enc_r(2'd3, 2'd0, 2'd0, 6'd28);        // WWD r3 -> 0x001F
        mem[52] = enc_r(2'd3, 2'd0, 2'd0, 6'd28);        // WWD r3 -> 0x001F (target for async reset mid-WWD)
        mem[53] = enc_j(4'd9, 12'd53);                   // Hold loop

        // ------------------------------------------------------------------
        // Phase 1: Initial async reset check
        // ------------------------------------------------------------------
        reset_n    = 1'b0;
        inputReady = 1'b0;
        #1;
        check();

        repeat (2) begin
            @(posedge clk);
            #1;
            check();
        end

        // Release reset mid-cycle after negedge clk; readM MUST assert immediately (before next posedge)
        @(negedge clk);
        #1;
        reset_n = 1'b1;
        mem_en  = 1'b1;
        #1;
        check();

        // ------------------------------------------------------------------
        // Phase 2: Execute entire program up to WWD at PC=52
        // ------------------------------------------------------------------
        for (cyc = 0; cyc < 260; cyc = cyc + 1) begin
            @(posedge clk);
            #1;
            check();
            // Stop right when WWD at PC=52 is in its EXEC cycle (output_port driven non-z!)
            if (address_ref == 16'd52 && !readM_ref) begin
                // Mid-program async reset after negedge clk while output_port is actively driven!
                @(negedge clk);
                #1;
                reset_n = 1'b0;
                mem_en  = 1'b0;
                #1;
                check(); // readM==0, address==0, num_inst==0, output_port===16'bz immediately!
                cyc = 999; // exit loop
            end
        end

        // Hold reset for 2 cycles
        repeat (2) begin
            @(posedge clk);
            #1;
            check();
        end

        // Release reset again after negedge clk; verify readM asserts immediately & RF reset to 0
        @(negedge clk);
        #1;
        reset_n = 1'b1;
        mem_en  = 1'b1;
        #1;
        check();

        // Run first ~60 cycles again (re-verifies PC=0, num_inst=0, R0..R3=0 after async reset)
        for (cyc = 0; cyc < 60; cyc = cyc + 1) begin
            @(posedge clk);
            #1;
            check();
        end

        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", mismatches, total_samples);
    end
endmodule
