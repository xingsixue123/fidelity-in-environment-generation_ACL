`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    logic        rst;
    logic        we_i;
    logic [4:0]  waddr_i;
    logic [4:0]  raddr_i;
    logic [31:0] data_i;
    logic [31:0] excepttype_i;
    logic [5:0]  int_i;
    logic [31:0] current_inst_addr_i;
    logic        is_in_delayslot_i;

    wire [31:0] data_o_ref,    data_o_dut;
    wire [31:0] count_o_ref,   count_o_dut;
    wire [31:0] compare_o_ref, compare_o_dut;
    wire [31:0] status_o_ref,  status_o_dut;
    wire [31:0] cause_o_ref,   cause_o_dut;
    wire [31:0] epc_o_ref,     epc_o_dut;
    wire [31:0] config_o_ref,  config_o_dut;
    wire [31:0] prid_o_ref,    prid_o_dut;
    wire        timer_int_o_ref, timer_int_o_dut;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [256:0] ref_vec = {data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref, timer_int_o_ref};
    wire [256:0] dut_vec = {data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut, timer_int_o_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    always @(posedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst=%b we=%b wa=%0d ra=%0d exc=%h\n  ref: data=%h cnt=%h cmp=%h st=%h ca=%h epc=%h cfg=%h prid=%h tint=%b\n  dut: data=%h cnt=%h cmp=%h st=%h ca=%h epc=%h cfg=%h prid=%h tint=%b",
                             $time, rst, we_i, waddr_i, raddr_i, excepttype_i,
                             data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref, timer_int_o_ref,
                             data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut, timer_int_o_dut);
                errors++;
            end
        end
    end

    logic [4:0]  read_addrs  [0:6];
    logic [4:0]  write_addrs [0:4];
    logic [31:0] exc_types   [0:6];
    integer i, seed;

    initial begin
        read_addrs[0] = 5'd9;
        read_addrs[1] = 5'd11;
        read_addrs[2] = 5'd12;
        read_addrs[3] = 5'd13;
        read_addrs[4] = 5'd14;
        read_addrs[5] = 5'd15;
        read_addrs[6] = 5'd16;

        write_addrs[0] = 5'd9;
        write_addrs[1] = 5'd11;
        write_addrs[2] = 5'd12;
        write_addrs[3] = 5'd13;
        write_addrs[4] = 5'd14;

        exc_types[0] = 32'h00000000;
        exc_types[1] = 32'h00000001;
        exc_types[2] = 32'h00000008;
        exc_types[3] = 32'h0000000a;
        exc_types[4] = 32'h0000000c;
        exc_types[5] = 32'h0000000d;
        exc_types[6] = 32'h0000000e;

        rst                 <= 1'b1;
        we_i                <= 1'b0;
        waddr_i             <= 5'd0;
        raddr_i             <= 5'd12;
        data_i              <= 32'd0;
        excepttype_i        <= 32'd0;
        int_i               <= 6'b000000;
        current_inst_addr_i <= 32'd0;
        is_in_delayslot_i   <= 1'b0;

        // Sync-safe reset across 2 rising edges; also verify data_o==0 while rst==1
        @(posedge clk);
        check_en <= 1'b1;
        raddr_i  <= 5'd15;
        @(posedge clk);
        rst     <= 1'b0;
        raddr_i <= 5'd9;

        // Read all 7 registers after reset
        for (i = 0; i < 7; i = i + 1) begin
            @(posedge clk);
            raddr_i <= read_addrs[i];
        end

        // Write COUNT (should override increment on that cycle)
        @(posedge clk);
        we_i    <= 1'b1;
        waddr_i <= 5'd9;
        data_i  <= 32'd100;
        raddr_i <= 5'd9;
        @(posedge clk);
        we_i    <= 1'b0;

        // Write COMPARE = 105 -> timer_int_o triggers when count_o == 105
        @(posedge clk);
        we_i    <= 1'b1;
        waddr_i <= 5'd11;
        data_i  <= 32'd105;
        raddr_i <= 5'd11;
        @(posedge clk);
        we_i    <= 1'b0;
        repeat (8) @(posedge clk); // passes 105 -> timer_int_o rises and holds

        // Writing COMPARE clears timer_int_o
        we_i    <= 1'b1;
        waddr_i <= 5'd11;
        data_i  <= 32'd500;
        @(posedge clk);
        we_i    <= 1'b0;
        repeat (2) @(posedge clk);

        // Write STATUS, EPC, CAUSE (test writable vs read-only bits of CAUSE), and int_i
        int_i   <= 6'b101010;
        we_i    <= 1'b1;
        waddr_i <= 5'd12;
        data_i  <= 32'h1000_FF01; // EXL=0
        raddr_i <= 5'd12;
        @(posedge clk);
        waddr_i <= 5'd14;
        data_i  <= 32'h0040_0020;
        raddr_i <= 5'd14;
        @(posedge clk);
        waddr_i <= 5'd13;
        data_i  <= 32'hFFFF_FFFF; // only bits [9:8], [22], [23] writable
        raddr_i <= 5'd13;
        @(posedge clk);
        data_i  <= 32'h0000_0000;
        @(posedge clk);
        we_i    <= 1'b0;
        int_i   <= 6'b010101;
        @(posedge clk);

        // Exceptions:
        // 1) Syscall (0x8) with EXL=0, not in delay slot -> sets EXL=1, BD=0, EPC=addr, ExcCode=8
        excepttype_i        <= 32'h00000008;
        current_inst_addr_i <= 32'h0000_1000;
        is_in_delayslot_i   <= 1'b0;
        @(posedge clk);
        // 2) Invalid inst (0xa) while EXL=1, in delay slot -> ExcCode=10, but EPC and BD must NOT change!
        excepttype_i        <= 32'h0000000a;
        current_inst_addr_i <= 32'h0000_2004;
        is_in_delayslot_i   <= 1'b1;
        @(posedge clk);
        // 3) Interrupt (0x1) while EXL=1, in delay slot -> EPC and BD DO update even when EXL=1!
        excepttype_i        <= 32'h00000001;
        current_inst_addr_i <= 32'h0000_3008;
        is_in_delayslot_i   <= 1'b1;
        @(posedge clk);
        // 4) ERET (0xe) -> clears EXL
        excepttype_i        <= 32'h0000000e;
        @(posedge clk);
        // 5) Overflow (0xc) with EXL=0, in delay slot -> EPC=addr-4, BD=1, ExcCode=12, EXL=1
        excepttype_i        <= 32'h0000000c;
        current_inst_addr_i <= 32'h0000_400C;
        is_in_delayslot_i   <= 1'b1;
        @(posedge clk);
        // 6) ERET
        excepttype_i        <= 32'h0000000e;
        @(posedge clk);
        // 7) Trap (0xd) with EXL=0, not in delay slot -> EPC=addr, BD=0, ExcCode=13, EXL=1
        excepttype_i        <= 32'h0000000d;
        current_inst_addr_i <= 32'h0000_5010;
        is_in_delayslot_i   <= 1'b0;
        @(posedge clk);
        // 8) Unknown exception value (0x5) -> changes nothing
        excepttype_i        <= 32'h00000005;
        current_inst_addr_i <= 32'h0000_6014;
        is_in_delayslot_i   <= 1'b1;
        @(posedge clk);
        // 9) ERET
        excepttype_i        <= 32'h0000000e;
        @(posedge clk);
        excepttype_i        <= 32'h00000000;
        @(posedge clk);

        // Sync-safe mid-run reset
        check_en <= 1'b0;
        rst      <= 1'b1;
        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst <= 1'b0;
        @(posedge clk);

        // Randomized stress (keep we_i and excepttype_i mutually exclusive to avoid undefined priority)
        seed = 32'h1122_3344;
        for (i = 0; i < 200; i = i + 1) begin
            @(posedge clk);
            int_i               <= $random(seed);
            raddr_i             <= read_addrs[({$random(seed)} % 7)];
            current_inst_addr_i <= {$random(seed)} & 32'hFFFF_FFFC;
            is_in_delayslot_i   <= $random(seed);
            if (({$random(seed)} % 5) == 0) begin
                we_i         <= 1'b0;
                excepttype_i <= exc_types[({$random(seed)} % 7)];
            end else if (({$random(seed)} % 3) == 0) begin
                we_i         <= 1'b1;
                waddr_i      <= write_addrs[({$random(seed)} % 5)];
                data_i       <= $random(seed);
                excepttype_i <= 32'h00000000;
            end else begin
                we_i         <= 1'b0;
                excepttype_i <= 32'h00000000;
            end
        end

        @(posedge clk);
        #2 $finish;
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
