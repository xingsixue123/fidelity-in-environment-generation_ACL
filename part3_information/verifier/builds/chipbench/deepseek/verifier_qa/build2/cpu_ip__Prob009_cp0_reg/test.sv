`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, we_i;
    logic [4:0] waddr_i, raddr_i;
    logic [31:0] data_i, excepttype_i, current_inst_addr_i;
    logic [5:0] int_i;
    logic is_in_delayslot_i;

    logic [31:0] data_r, count_r, compare_r, status_r, cause_r, epc_r, config_r, prid_r;
    logic [31:0] data_d, count_d, compare_d, status_d, cause_d, epc_d, config_d, prid_d;
    logic timer_r, timer_d;
    integer errors = 0, samples = 0;

    RefModule r(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i),
        .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_r), .count_o(count_r), .compare_o(compare_r), .status_o(status_r),
        .cause_o(cause_r), .epc_o(epc_r), .config_o(config_r), .prid_o(prid_r), .timer_int_o(timer_r));
    TopModule d(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i),
        .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_d), .count_o(count_d), .compare_o(compare_d), .status_o(status_d),
        .cause_o(cause_d), .epc_o(epc_d), .config_o(config_d), .prid_o(prid_d), .timer_int_o(timer_d));

    reg check_data = 1'b0;
    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (check_data && !(data_r === (data_r ^ data_d ^ data_r))) errors = errors + 1;
        if (!({count_r,compare_r,status_r,cause_r,epc_r,config_r,prid_r,timer_r} ===
              ({count_r,compare_r,status_r,cause_r,epc_r,config_r,prid_r,timer_r} ^
               {count_d,compare_d,status_d,cause_d,epc_d,config_d,prid_d,timer_d} ^
               {count_r,compare_r,status_r,cause_r,epc_r,config_r,prid_r,timer_r}))) errors = errors + 1;
    end

    task automatic do_write(input [4:0] addr, input [31:0] val);
        begin
            @(posedge clk);
            we_i <= 1; waddr_i <= addr; data_i <= val;
            @(posedge clk);
            we_i <= 0;
        end
    endtask

    task automatic do_read(input [4:0] addr);
        begin
            @(posedge clk);
            raddr_i <= addr;
        end
    endtask

    task automatic do_exception(input [31:0] et, input [31:0] pc, input logic ds);
        begin
            @(posedge clk);
            excepttype_i <= et; current_inst_addr_i <= pc; is_in_delayslot_i <= ds;
            @(posedge clk);
            excepttype_i <= 0;
        end
    endtask

    integer i;
    initial begin
        rst = 1; we_i = 0; waddr_i = 0; raddr_i = 0; data_i = 0;
        excepttype_i = 0; int_i = 0; current_inst_addr_i = 0; is_in_delayslot_i = 0;
        repeat (2) @(posedge clk);
        raddr_i = 5'd0;
        @(negedge clk); rst = 0;
        @(posedge clk); @(negedge clk); check_data = 1'b1;
        do_read(5'd9); do_read(5'd11); do_read(5'd12); do_read(5'd13);
        do_read(5'd14); do_read(5'd16); do_read(5'd15);
        do_write(5'd9, 32'd100);
        do_read(5'd9);
        do_write(5'd11, 32'd110);
        repeat (20) @(posedge clk);
        do_write(5'd11, 32'd0);
        do_write(5'd12, 32'h00000000);
        do_read(5'd12);
        do_exception(32'h8, 32'h100, 0);
        do_read(5'd12); do_read(5'd13); do_read(5'd14);
        do_exception(32'h8, 32'h200, 1);
        do_read(5'd13); do_read(5'd14);
        do_exception(32'h0e, 0, 0);
        do_read(5'd12);
        do_exception(32'h0a, 32'h300, 1);
        do_read(5'd13); do_read(5'd14);
        do_exception(32'h0e, 0, 0);
        do_exception(32'h0c, 32'h400, 0);
        do_read(5'd13); do_read(5'd14);
        do_exception(32'h0e, 0, 0);
        do_exception(32'h0d, 32'h500, 0);
        do_read(5'd13); do_read(5'd14);
        do_exception(32'h0e, 0, 0);
        do_exception(32'h1, 32'h600, 0);
        do_read(5'd13); do_read(5'd14); do_read(5'd12);
        do_exception(32'h0e, 0, 0);
        do_write(5'd14, 32'hDEADBEEF);
        do_read(5'd14);
        repeat (400) begin
            @(posedge clk);
            we_i <= $urandom;
            waddr_i <= (($urandom & 1) ? 5'd9 : 5'd14);
            data_i <= $urandom;
            raddr_i <= 5'd9 + ($urandom % 4);
            excepttype_i <= 0;
            int_i <= 6'd0;
            is_in_delayslot_i <= $urandom;
        end
        @(posedge clk); we_i <= 0;
        repeat (20) begin
            @(posedge clk);
            we_i <= 0;
            excepttype_i <= (($urandom & 7) == 0) ? (($urandom & 1) ? 32'h8 : 32'h0e) : 32'd0;
            current_inst_addr_i <= $urandom;
            is_in_delayslot_i <= $urandom;
        end
        @(posedge clk); excepttype_i <= 0;
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
