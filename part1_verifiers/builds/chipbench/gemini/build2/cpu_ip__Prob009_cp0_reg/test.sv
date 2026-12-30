`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst;
    logic        we_i;
    logic [4:0]  waddr_i;
    logic [4:0]  raddr_i;
    logic [31:0] data_i;
    logic [31:0] excepttype_i;
    logic [5:0]  int_i;
    logic [31:0] current_inst_addr_i;
    logic        is_in_delayslot_i;

    wire [31:0] data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref;
    wire        timer_int_o_ref;
    wire [31:0] data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut;
    wire        timer_int_o_dut;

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

    reg [4:0]  RD_REGS [0:6];
    reg [4:0]  WR_REGS [0:4];
    reg [31:0] EXC_OPS [0:6];

    integer i, seed;
    logic [4:0]  w_sel;
    logic [31:0] d_val;
    int          mode_sel;

    initial begin
        RD_REGS[0] = 5'd9;  RD_REGS[1] = 5'd11; RD_REGS[2] = 5'd12; RD_REGS[3] = 5'd13;
        RD_REGS[4] = 5'd14; RD_REGS[5] = 5'd15; RD_REGS[6] = 5'd16;
        WR_REGS[0] = 5'd9;  WR_REGS[1] = 5'd11; WR_REGS[2] = 5'd12; WR_REGS[3] = 5'd13; WR_REGS[4] = 5'd14;
        EXC_OPS[0] = 32'h0; EXC_OPS[1] = 32'h1; EXC_OPS[2] = 32'h8; EXC_OPS[3] = 32'ha;
        EXC_OPS[4] = 32'hc; EXC_OPS[5] = 32'hd; EXC_OPS[6] = 32'he;
        seed = 32'h0009_ABCD;
        rst = 1'b1;
        we_i = 1'b0;
        waddr_i = 5'd0;
        raddr_i = 5'd15;
        data_i = 32'd0;
        excepttype_i = 32'd0;
        int_i = 6'b000000;
        current_inst_addr_i = 32'd0;
        is_in_delayslot_i = 1'b0;

        // Reset for 2 cycles; verify data_o == 0 while rst == 1
        @(posedge clk);
        @(posedge clk);
        rst <= 1'b0;

        // Read all 7 defined registers combinationally (including negedge raddr_i change)
        for (i = 0; i < 7; i = i + 1) begin
            @(negedge clk);
            raddr_i <= RD_REGS[i];
            @(posedge clk);
        end
        // Verify compare_o == 0 does NOT assert timer_int_o when count_o wraps or is 0
        @(posedge clk);
        we_i <= 1'b1; waddr_i <= 5'd9; data_i <= 32'hFFFF_FFFE;
        @(posedge clk);
        we_i <= 1'b0;
        repeat (4) @(posedge clk);

        // Set compare_o = 10, count_o = 6, let count_o reach 10 and trigger timer_int_o
        @(posedge clk); we_i <= 1'b1; waddr_i <= 5'd11; data_i <= 32'd10;
        @(posedge clk); we_i <= 1'b1; waddr_i <= 5'd9;  data_i <= 32'd6;
        @(posedge clk); we_i <= 1'b0;
        repeat (8) @(posedge clk); // timer_int_o rises and stays high

        // Clear timer_int_o by writing COMPARE
        @(posedge clk); we_i <= 1'b1; waddr_i <= 5'd11; data_i <= 32'd100;
        @(posedge clk); we_i <= 1'b0;
        repeat (2) @(posedge clk);

        // Write STATUS, EPC, CAUSE (avoiding bits 27:22 so [9:8] and [9:8,23:22] both match while testing RO bits)
        @(posedge clk); we_i <= 1'b1; waddr_i <= 5'd12; data_i <= 32'h1000_FF01; raddr_i <= 5'd12;
        @(posedge clk); we_i <= 1'b1; waddr_i <= 5'd14; data_i <= 32'h0040_1234; raddr_i <= 5'd14;
        @(posedge clk); we_i <= 1'b1; waddr_i <= 5'd13; data_i <= 32'h8000_037F; raddr_i <= 5'd13; // RO bits must not change, [9:8] must change
        @(posedge clk); we_i <= 1'b1; waddr_i <= 5'd13; data_i <= 32'h0000_0100;
        @(posedge clk); we_i <= 1'b0;

        // Hardware interrupts int_i -> cause_o[15:10]
        @(posedge clk); int_i <= 6'b101010;
        @(posedge clk); int_i <= 6'b010101;
        @(posedge clk); int_i <= 6'b111111;
        @(posedge clk); int_i <= 6'b000000;

        // Exception handling: EXL=0, not in delay slot -> syscall (0x8)
        @(posedge clk);
        excepttype_i <= 32'h0000_0008; current_inst_addr_i <= 32'h0000_1000; is_in_delayslot_i <= 1'b0;
        @(posedge clk);
        // Now EXL==1! Try invalid instruction (0xa): epc_o and BD must NOT change, ExcCode updates to 10
        excepttype_i <= 32'h0000_000a; current_inst_addr_i <= 32'h0000_2000; is_in_delayslot_i <= 1'b1;
        @(posedge clk);
        // Now EXL==1! Try external interrupt (0x1) in delay slot: epc_o and BD MUST update even while EXL==1!
        excepttype_i <= 32'h0000_0001; current_inst_addr_i <= 32'h0000_3004; is_in_delayslot_i <= 1'b1;
        @(posedge clk);
        // ERET clears EXL
        excepttype_i <= 32'h0000_000e;
        @(posedge clk);
        // Overflow (0xc) in delay slot with EXL==0
        excepttype_i <= 32'h0000_000c; current_inst_addr_i <= 32'h0000_4008; is_in_delayslot_i <= 1'b1;
        @(posedge clk);
        // Trap (0xd) with EXL==1 (epc/BD hold)
        excepttype_i <= 32'h0000_000d; current_inst_addr_i <= 32'h0000_5000; is_in_delayslot_i <= 1'b0;
        @(posedge clk);
        // ERET then Trap (0xd) with EXL==0, not in delay slot
        excepttype_i <= 32'h0000_000e;
        @(posedge clk);
        excepttype_i <= 32'h0000_000d; current_inst_addr_i <= 32'h0000_6000; is_in_delayslot_i <= 1'b0;
        @(posedge clk);
        // ERET then invalid inst (0xa) with EXL==0, in delay slot
        excepttype_i <= 32'h0000_000e;
        @(posedge clk);
        excepttype_i <= 32'h0000_000a; current_inst_addr_i <= 32'h0000_700C; is_in_delayslot_i <= 1'b1;
        @(posedge clk);
        // Unrecognized excepttype (0x5): should change nothing
        excepttype_i <= 32'h0000_0005; current_inst_addr_i <= 32'h0000_8000; is_in_delayslot_i <= 1'b0;
        @(posedge clk);
        excepttype_i <= 32'h0000_0000;
        repeat (2) @(posedge clk);

        // Synchronous-safe mid-run reset
        @(negedge clk); #3;
        rst = 1'b1;
        raddr_i = 5'd12;
        @(posedge clk);
        @(posedge clk);
        rst <= 1'b0;
        repeat (2) @(posedge clk);

        // Randomized stress (mutually exclusive we_i vs non-zero excepttype_i; avoid COMPARE write on exact match cycle)
        repeat (250) begin
            @(posedge clk);
            int_i               <= $random(seed);
            raddr_i             <= RD_REGS[($unsigned($random(seed))) % 7];
            current_inst_addr_i <= {($random(seed) & 32'h3FFF_FFFF), 2'b00};
            is_in_delayslot_i   <= $random(seed);
            mode_sel            = ($unsigned($random(seed))) % 5;
            if (mode_sel == 0) begin
                // Register write
                we_i         <= 1'b1;
                excepttype_i <= 32'd0;
                w_sel        = WR_REGS[($unsigned($random(seed))) % 5];
                waddr_i      <= w_sel;
                d_val        = $random(seed);
                if (w_sel == 5'd13) begin
                    d_val = d_val & 32'hF03F_FFFF; // mask bits 27:22 for portable Cause writability
                end else if (w_sel == 5'd11) begin
                    // avoid writing COMPARE on exact cycle count_o == compare_o
                    if (compare_o_ref != 32'd0 && count_o_ref == compare_o_ref) begin
                        we_i <= 1'b0;
                    end
                    d_val = count_o_ref + 32'd5; // trigger timer interrupts periodically
                end
                data_i <= d_val;
            end else if (mode_sel == 1) begin
                // Exception
                we_i         <= 1'b0;
                excepttype_i <= EXC_OPS[($unsigned($random(seed))) % 7];
            end else begin
                // Idle count
                we_i         <= 1'b0;
                excepttype_i <= 32'd0;
            end
        end

        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk, negedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
