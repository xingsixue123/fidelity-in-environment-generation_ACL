`timescale 1 ps/1 ps

module tb();
    logic        clk = 0;
    logic        rst;
    logic        we_i;
    logic [4:0]  waddr_i, raddr_i;
    logic [31:0] data_i, excepttype_i;
    logic [5:0]  int_i;
    logic [31:0] current_inst_addr_i;
    logic        is_in_delayslot_i;

    logic [31:0] data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref;
    logic        timer_int_o_ref;
    logic [31:0] data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut;
    logic        timer_int_o_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk                 (clk),
        .rst                 (rst),
        .we_i                (we_i),
        .waddr_i             (waddr_i),
        .raddr_i             (raddr_i),
        .data_i              (data_i),
        .excepttype_i        (excepttype_i),
        .int_i               (int_i),
        .current_inst_addr_i (current_inst_addr_i),
        .is_in_delayslot_i   (is_in_delayslot_i),
        .data_o              (data_o_ref),
        .count_o             (count_o_ref),
        .compare_o           (compare_o_ref),
        .status_o            (status_o_ref),
        .cause_o             (cause_o_ref),
        .epc_o               (epc_o_ref),
        .config_o            (config_o_ref),
        .prid_o              (prid_o_ref),
        .timer_int_o         (timer_int_o_ref)
    );

    TopModule top_module1 (
        .clk                 (clk),
        .rst                 (rst),
        .we_i                (we_i),
        .waddr_i             (waddr_i),
        .raddr_i             (raddr_i),
        .data_i              (data_i),
        .excepttype_i        (excepttype_i),
        .int_i               (int_i),
        .current_inst_addr_i (current_inst_addr_i),
        .is_in_delayslot_i   (is_in_delayslot_i),
        .data_o              (data_o_dut),
        .count_o             (count_o_dut),
        .compare_o           (compare_o_dut),
        .status_o            (status_o_dut),
        .cause_o             (cause_o_dut),
        .epc_o               (epc_o_dut),
        .config_o            (config_o_dut),
        .prid_o              (prid_o_dut),
        .timer_int_o         (timer_int_o_dut)
    );

    wire [256:0] ref_vec = {data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref, timer_int_o_ref};
    wire [256:0] dut_vec = {data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut, timer_int_o_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10) begin
                    $display("Mismatch at time %0t: rst=%b we=%b wa=%0d ra=%0d exc=%h", $time, rst, we_i, waddr_i, raddr_i, excepttype_i);
                    if (data_o_ref !== data_o_dut)           $display("  data_o:    ref=%h dut=%h", data_o_ref, data_o_dut);
                    if (count_o_ref !== count_o_dut)         $display("  count_o:   ref=%h dut=%h", count_o_ref, count_o_dut);
                    if (compare_o_ref !== compare_o_dut)     $display("  compare_o: ref=%h dut=%h", compare_o_ref, compare_o_dut);
                    if (status_o_ref !== status_o_dut)       $display("  status_o:  ref=%h dut=%h", status_o_ref, status_o_dut);
                    if (cause_o_ref !== cause_o_dut)         $display("  cause_o:   ref=%h dut=%h", cause_o_ref, cause_o_dut);
                    if (epc_o_ref !== epc_o_dut)             $display("  epc_o:     ref=%h dut=%h", epc_o_ref, epc_o_dut);
                    if (config_o_ref !== config_o_dut)       $display("  config_o:  ref=%h dut=%h", config_o_ref, config_o_dut);
                    if (prid_o_ref !== prid_o_dut)           $display("  prid_o:    ref=%h dut=%h", prid_o_ref, prid_o_dut);
                    if (timer_int_o_ref !== timer_int_o_dut) $display("  timer_int: ref=%b dut=%b", timer_int_o_ref, timer_int_o_dut);
                end
                errors++;
            end
        end
    end

    localparam logic [4:0] R_COUNT   = 5'd9;
    localparam logic [4:0] R_COMPARE = 5'd11;
    localparam logic [4:0] R_STATUS  = 5'd12;
    localparam logic [4:0] R_CAUSE   = 5'd13;
    localparam logic [4:0] R_EPC     = 5'd14;
    localparam logic [4:0] R_PRID    = 5'd15;
    localparam logic [4:0] R_CONFIG  = 5'd16;

    logic [4:0]  raddrs [0:6];
    logic [4:0]  waddrs [0:4];
    logic [31:0] excs   [0:6];

    initial begin
        raddrs[0] = R_COUNT; raddrs[1] = R_COMPARE; raddrs[2] = R_STATUS;
        raddrs[3] = R_CAUSE; raddrs[4] = R_EPC; raddrs[5] = R_PRID; raddrs[6] = R_CONFIG;
        waddrs[0] = R_COUNT; waddrs[1] = R_COMPARE; waddrs[2] = R_STATUS;
        waddrs[3] = R_CAUSE; waddrs[4] = R_EPC;
        excs[0] = 32'h0; excs[1] = 32'h1; excs[2] = 32'h8;
        excs[3] = 32'ha; excs[4] = 32'hc; excs[5] = 32'hd; excs[6] = 32'he;

        rst                 <= 1'b1;
        we_i                <= 1'b0;
        waddr_i             <= 5'd0;
        raddr_i             <= R_STATUS;
        data_i              <= 32'd0;
        excepttype_i        <= 32'd0;
        int_i               <= 6'd0;
        current_inst_addr_i <= 32'd0;
        is_in_delayslot_i   <= 1'b0;

        repeat (2) @(posedge clk);
        check_en <= 1'b1;
        // Verify data_o is 0 while rst=1 even when reading non-zero status/prid/config
        raddr_i <= R_PRID;   @(posedge clk);
        raddr_i <= R_CONFIG; @(posedge clk);

        // Release reset and read all 7 registers
        rst <= 1'b0;
        raddr_i <= R_COUNT;   @(posedge clk);
        raddr_i <= R_COMPARE; @(posedge clk);
        raddr_i <= R_STATUS;  @(posedge clk);
        raddr_i <= R_CAUSE;   @(posedge clk);
        raddr_i <= R_EPC;     @(posedge clk);
        raddr_i <= R_PRID;    @(posedge clk);
        raddr_i <= R_CONFIG;  @(posedge clk);

        // Test timer interrupt: set COMPARE = 20, wait for COUNT to hit 20, then clear via COMPARE write
        we_i <= 1'b1; waddr_i <= R_COMPARE; data_i <= 32'd20; raddr_i <= R_COMPARE; @(posedge clk);
        we_i <= 1'b0; raddr_i <= R_COUNT;
        repeat (16) @(posedge clk); // count crosses 20 -> timer_int_o rises and stays 1
        // Clear timer_int_o by writing COMPARE
        we_i <= 1'b1; waddr_i <= R_COMPARE; data_i <= 32'd0; @(posedge clk);
        we_i <= 1'b0; @(posedge clk);

        // Write COUNT directly (must override that cycle's increment)
        we_i <= 1'b1; waddr_i <= R_COUNT; data_i <= 32'h0000_0100; raddr_i <= R_COUNT; @(posedge clk);
        we_i <= 1'b0; repeat (2) @(posedge clk);

        // Write STATUS, EPC, and CAUSE (only bits [9:8], [22], [23] writable; keep [27:24]=0)
        we_i <= 1'b1; waddr_i <= R_STATUS; data_i <= 32'h1000_FF01; raddr_i <= R_STATUS; @(posedge clk);
        waddr_i <= R_EPC; data_i <= 32'h0040_0010; raddr_i <= R_EPC; @(posedge clk);
        int_i <= 6'b101010;
        waddr_i <= R_CAUSE; data_i <= 32'h80C0_03FF; raddr_i <= R_CAUSE; @(posedge clk); // bits 31, 6:2, 1:0 must not change
        we_i <= 1'b0; @(posedge clk);
        // Clear writable CAUSE bits
        we_i <= 1'b1; waddr_i <= R_CAUSE; data_i <= 32'h0000_0000; @(posedge clk);
        we_i <= 1'b0; int_i <= 6'b010101; @(posedge clk);

        // Exceptions when EXL == 0 (not in delay slot, then in delay slot)
        // Syscall (0x8), not in delay slot
        excepttype_i <= 32'h8; current_inst_addr_i <= 32'h0000_1000; is_in_delayslot_i <= 1'b0; @(posedge clk);
        // While EXL == 1, another syscall (0x8) / invalid (0xa) / ov (0xc) / trap (0xd) must NOT overwrite EPC or BD!
        excepttype_i <= 32'ha; current_inst_addr_i <= 32'h0000_2000; is_in_delayslot_i <= 1'b1; @(posedge clk);
        excepttype_i <= 32'hc; current_inst_addr_i <= 32'h0000_3000; is_in_delayslot_i <= 1'b1; @(posedge clk);
        excepttype_i <= 32'hd; current_inst_addr_i <= 32'h0000_4000; is_in_delayslot_i <= 1'b1; @(posedge clk);
        // Interrupt (0x1) DOES overwrite EPC and BD even when EXL == 1!
        excepttype_i <= 32'h1; current_inst_addr_i <= 32'h0000_5008; is_in_delayslot_i <= 1'b1; @(posedge clk);
        // ERET (0xe) clears EXL
        excepttype_i <= 32'he; @(posedge clk);
        // Now EXL == 0: test delay-slot exception (0xc) -> epc = addr - 4, BD = 1
        excepttype_i <= 32'hc; current_inst_addr_i <= 32'h0000_600C; is_in_delayslot_i <= 1'b1; @(posedge clk);
        // ERET clears EXL
        excepttype_i <= 32'he; @(posedge clk);
        // Non-delay-slot exception (0xd) -> epc = addr, BD = 0
        excepttype_i <= 32'hd; current_inst_addr_i <= 32'h0000_7014; is_in_delayslot_i <= 1'b0; @(posedge clk);
        // ERET clears EXL
        excepttype_i <= 32'he; @(posedge clk);
        // Unmapped exception (e.g. 0x5) changes nothing
        excepttype_i <= 32'h5; current_inst_addr_i <= 32'h0000_8000; is_in_delayslot_i <= 1'b1; @(posedge clk);
        // Interrupt when EXL == 0, non-delay-slot
        excepttype_i <= 32'h1; current_inst_addr_i <= 32'h0000_9004; is_in_delayslot_i <= 1'b0; @(posedge clk);
        excepttype_i <= 32'h0; @(posedge clk);

        // Mid-run reset (mask 1 cycle until first reset edge so both sync and async resets pass)
        check_en <= 1'b0;
        rst <= 1'b1;
        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst <= 1'b0;
        repeat (3) @(posedge clk);

        // Randomized stress (separate we_i and excepttype_i cycles to avoid unspecified priority)
        repeat (100) begin
            @(posedge clk);
            raddr_i <= raddrs[$urandom_range(0, 6)];
            int_i   <= $urandom_range(0, 63);
            if ($urandom_range(0, 2) == 0) begin
                we_i <= 1'b1;
                waddr_i <= waddrs[$urandom_range(0, 4)];
                data_i <= $urandom & 32'hF0FF_FFFF; // keep [27:24]=0 for CAUSE
                excepttype_i <= 32'd0;
            end else begin
                we_i <= 1'b0;
                excepttype_i <= excs[$urandom_range(0, 6)];
                current_inst_addr_i <= {$urandom_range(0, 65535), 14'd0, 2'b00};
                is_in_delayslot_i <= $urandom_range(0, 1);
            end
        end

        @(posedge clk);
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
