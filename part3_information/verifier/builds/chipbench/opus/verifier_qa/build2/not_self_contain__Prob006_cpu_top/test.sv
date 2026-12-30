`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic inputReady;
    logic reset_n;
    wire readM_ref;
    wire readM_dut;
    wire [15:0] address_ref;
    wire [15:0] address_dut;
    wire [15:0] num_inst_ref;
    wire [15:0] num_inst_dut;
    wire [15:0] output_port_ref;
    wire [15:0] output_port_dut;
    wire [15:0] data_ref;
    wire [15:0] data_dut;

    // ---- program memory (instructions ADI, LHI, ORI, ADD, SUB, AND, ORR, NOT, TCP, SHL, SHR, WWD, BNE, BEQ, JMP)
    logic [15:0] mem [0:255];
    initial begin
        for (int i = 0; i < 256; i++) mem[i] = 16'h0000;
        mem[0] = 16'h6112;   // LHI r1, 0x12        r1 = 0x1200
        mem[1] = 16'h5534;   // ORI r1, r1, 0x34    r1 = 0x1234
        mem[2] = 16'hf41c;   // WWD r1
        mem[3] = 16'h4205;   // ADI r2, r0, 5
        mem[4] = 16'h4300;   // ADI r3, r0, 0
        mem[5] = 16'hfec0;   // loop1: ADD r3, r3, r2
        mem[6] = 16'hfc1c;   // WWD r3
        mem[7] = 16'h4aff;   // ADI r2, r2, -1
        mem[8] = 16'h08fd;   // BNE r2, r0, loop1 (taken 4x)
        mem[9] = 16'hfc1c;   // WWD r3              (15)
        mem[10] = 16'hfd01;   // SUB r0, r3, r1
        mem[11] = 16'hf01c;   // WWD r0
        mem[12] = 16'hf783;   // ORR r2, r1, r3
        mem[13] = 16'hf81c;   // WWD r2
        mem[14] = 16'hf882;   // AND r2, r2, r0
        mem[15] = 16'hf81c;   // WWD r2
        mem[16] = 16'hf444;   // NOT r1, r1
        mem[17] = 16'hf41c;   // WWD r1
        mem[18] = 16'hfcc5;   // TCP r3, r3
        mem[19] = 16'hfc1c;   // WWD r3
        mem[20] = 16'hf486;   // SHL r2, r1
        mem[21] = 16'hf81c;   // WWD r2
        mem[22] = 16'hfc87;   // SHR r2, r3 (negative: arithmetic)
        mem[23] = 16'hf81c;   // WWD r2
        mem[24] = 16'h1502;   // BEQ r1, r1, +2 (taken)
        mem[25] = 16'hf01c;   // WWD r0 (skipped)
        mem[26] = 16'h1103;   // BEQ r0, r1, +3 (not taken)
        mem[27] = 16'h457f;   // ADI r1, r1, 0x7F
        mem[28] = 16'h4580;   // ADI r1, r1, -128
        mem[29] = 16'hf41c;   // WWD r1
        mem[30] = 16'h0504;   // BNE r1, r1, +4 (not taken)
        mem[31] = 16'h9022;   // JMP 34
        mem[32] = 16'hf01c;   // WWD r0 (skipped)
        mem[33] = 16'hf81c;   // WWD r2 (skipped)
        mem[34] = 16'h6012;   // LHI r0, 0x12
        mem[35] = 16'h5081;   // ORI r0, r0, 0x81 (sign-extended)
        mem[36] = 16'hf01c;   // WWD r0
        mem[37] = 16'h530f;   // ORI r3, r0, 0x0F
        mem[38] = 16'hff00;   // ADD r0, r3, r3
        mem[39] = 16'hf01c;   // WWD r0
        mem[40] = 16'hfc1c;   // WWD r3
        mem[41] = 16'h6200;   // LHI r2, 0          r2 = 0
        mem[42] = 16'h4903;   // ADI r1, r2, 3       r1 = 3
        mem[43] = 16'h4a01;   // loop2: ADI r2, r2, 1
        mem[44] = 16'hf81c;   // WWD r2
        mem[45] = 16'h1902;   // BEQ r2, r1, +2 (exit)
        mem[46] = 16'h902b;   // JMP loop2
        mem[47] = 16'hf41c;   // WWD r1
        mem[48] = 16'h4540;   // ADI r1, r1, 0x40
        mem[49] = 16'hf6c1;   // SUB r3, r1, r2
        mem[50] = 16'hfc1c;   // WWD r3
        mem[51] = 16'h9033;   // end: JMP end (endless loop)
    end
    // One memory answers the reference's requests (the design's only when the reference does not request).
    // Each CPU gets its own copy of the data bus so that a design cannot disturb the reference.
    wire        req_ref = (readM_ref === 1'b1);
    wire        req_dut = (readM_dut === 1'b1);
    wire        mreq    = req_ref | req_dut;
    wire [15:0] maddr   = req_ref ? address_ref : address_dut;
    wire [15:0] mval    = mem[maddr[7:0]];
    assign data_ref = mreq ? mval : 16'bz;
    assign data_dut = mreq ? mval : 16'bz;
    logic rdy_rnd = 1'b1;          // memory latency: inputReady = request & rdy_rnd
    int   rdy_prob = 100;
    assign inputReady = mreq & rdy_rnd;
    initial forever begin
        @(posedge clk);
        rdy_rnd <= ($urandom_range(0, 99) < rdy_prob);
    end

    RefModule good1 (
        .readM(readM_ref),
        .address(address_ref),
        .data(data_ref),
        .inputReady(inputReady),
        .reset_n(reset_n),
        .clk(clk),
        .num_inst(num_inst_ref),
        .output_port(output_port_ref) );

    TopModule top_module1 (
        .readM(readM_dut),
        .address(address_dut),
        .data(data_dut),
        .inputReady(inputReady),
        .reset_n(reset_n),
        .clk(clk),
        .num_inst(num_inst_dut),
        .output_port(output_port_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_readM = 0;
    int errortime_readM = 0;
    int errors_address = 0;
    int errortime_address = 0;
    int errors_num_inst = 0;
    int errortime_num_inst = 0;
    int errors_output_port = 0;
    int errortime_output_port = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (readM_ref !== (readM_ref ^ readM_dut ^ readM_ref)) begin
            if (errors_readM == 0) errortime_readM = $time;
            errors_readM++;
            mm = 1;
        end
        if (address_ref !== (address_ref ^ address_dut ^ address_ref)) begin
            if (errors_address == 0) errortime_address = $time;
            errors_address++;
            mm = 1;
        end
        if (num_inst_ref !== (num_inst_ref ^ num_inst_dut ^ num_inst_ref)) begin
            if (errors_num_inst == 0) errortime_num_inst = $time;
            errors_num_inst++;
            mm = 1;
        end
        if (output_port_ref !== output_port_dut) begin
            if (errors_output_port == 0) errortime_output_port = $time;
            errors_output_port++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        reset_n = 1;
        #1 reset_n = 0;
        repeat (3) @(posedge clk);
        #2 reset_n = 1;                         // the fetch of address 0 starts at once
        repeat (35) @(posedge clk);
        rdy_prob = 60;
        repeat (20) @(posedge clk);
        // asynchronous reset in the middle of the program
        @(negedge clk); #2 reset_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); #2 reset_n = 1;
        repeat (400) @(posedge clk);
        rdy_prob = 100;
        repeat (100) @(posedge clk);
        rdy_prob = 40;
        repeat (200) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_readM) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "readM", errors_readM, errortime_readM);
        else $display("Hint: Output '%s' has no mismatches.", "readM");
        if (errors_address) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "address", errors_address, errortime_address);
        else $display("Hint: Output '%s' has no mismatches.", "address");
        if (errors_num_inst) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "num_inst", errors_num_inst, errortime_num_inst);
        else $display("Hint: Output '%s' has no mismatches.", "num_inst");
        if (errors_output_port) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "output_port", errors_output_port, errortime_output_port);
        else $display("Hint: Output '%s' has no mismatches.", "output_port");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
