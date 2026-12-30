`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst, we_i;
    reg [4:0] waddr_i, raddr_i;
    reg [31:0] data_i, excepttype_i, current_inst_addr_i;
    reg [5:0] int_i;
    reg is_in_delayslot_i;
    wire [31:0] data_o_ref, data_o_dut;
    wire [31:0] count_o_ref, count_o_dut;
    wire [31:0] compare_o_ref, compare_o_dut;
    wire [31:0] status_o_ref, status_o_dut;
    wire [31:0] cause_o_ref, cause_o_dut;
    wire [31:0] epc_o_ref, epc_o_dut;
    wire [31:0] config_o_ref, config_o_dut;
    wire [31:0] prid_o_ref, prid_o_dut;
    wire timer_int_o_ref, timer_int_o_dut;
    integer errors = 0, samples = 0, i;
    reg [31:0] excs [0:5];

    RefModule r(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i),
        .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref),
        .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref),
        .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
    TopModule d(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i),
        .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut),
        .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut),
        .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (data_o_ref !== data_o_dut) errors = errors + 1;
            if (count_o_ref !== count_o_dut) errors = errors + 1;
            if (compare_o_ref !== compare_o_dut) errors = errors + 1;
            if (status_o_ref !== status_o_dut) errors = errors + 1;
            if (cause_o_ref !== cause_o_dut) errors = errors + 1;
            if (epc_o_ref !== epc_o_dut) errors = errors + 1;
            if (config_o_ref !== config_o_dut) errors = errors + 1;
            if (prid_o_ref !== prid_o_dut) errors = errors + 1;
            if (timer_int_o_ref !== timer_int_o_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    task automatic wr(input [4:0] a, input [31:0] v);
        begin
            @(negedge clk);
            we_i = 1; waddr_i = a; data_i = v;
            @(negedge clk);
            we_i = 0;
        end
    endtask

    initial begin
        excs[0] = 1; excs[1] = 8; excs[2] = 10; excs[3] = 12; excs[4] = 13; excs[5] = 14;
        rst = 1; we_i = 0; waddr_i = 0; raddr_i = 0; data_i = 0; excepttype_i = 0;
        int_i = 0; current_inst_addr_i = 0; is_in_delayslot_i = 0;
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 0;
        @(posedge clk); #1 check;
        @(negedge clk) raddr_i = 5'd0;
        @(posedge clk); #1 check;
        @(negedge clk) raddr_i = 5'd9;
        @(posedge clk); #1 check;
        @(negedge clk) raddr_i = 5'd11;
        @(posedge clk); #1 check;
        @(negedge clk) raddr_i = 5'd12;
        @(posedge clk); #1 check;
        @(negedge clk) raddr_i = 5'd13;
        @(posedge clk); #1 check;
        @(negedge clk) raddr_i = 5'd14;
        @(posedge clk); #1 check;
        @(negedge clk) raddr_i = 5'd15;
        @(posedge clk); #1 check;
        @(negedge clk) raddr_i = 5'd16;
        @(posedge clk); #1 check;

        wr(5'd9, 32'h12345678);
        wr(5'd11, 32'd0);
        wr(5'd12, 32'h00000010);
        wr(5'd13, 32'h00C0A500);
        wr(5'd14, 32'hABCDEF01);
        wr(5'd9, 32'd200);
        @(negedge clk) raddr_i = 5'd9;
        #1 data_i = count_o_ref + 32'd3;
        @(negedge clk) begin we_i = 1; waddr_i = 5'd11; data_i = count_o_ref + 32'd3; end
        @(negedge clk) we_i = 0;
        repeat (8) @(posedge clk);

        for (i = 0; i < 6; i = i + 1) begin
            @(negedge clk);
            we_i = 0; raddr_i = 5'd13;
            current_inst_addr_i = 32'h1000 + i * 4;
            is_in_delayslot_i = i[0];
            excepttype_i = excs[i];
            int_i = i[5:0];
        end
        @(negedge clk) excepttype_i = 0;
        repeat (2) @(posedge clk);

        for (i = 0; i < 500; i = i + 1) begin
            @(negedge clk);
            we_i = (($urandom % 3) == 0);
            waddr_i = 9 + ($urandom % 6);
            data_i = $urandom;
            raddr_i = (($urandom % 7) == 0) ? 5'd0 : (9 + ($urandom % 8));
            if (raddr_i == 5'd10) raddr_i = 5'd11;
            int_i = $urandom;
            current_inst_addr_i = $urandom;
            is_in_delayslot_i = $urandom;
            if (we_i) excepttype_i = 0;
            else excepttype_i = (($urandom % 5) == 0) ? excs[$urandom % 6] : 32'd0;
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
