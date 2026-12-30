`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst;
    logic we_i;
    logic [4:0] waddr_i;
    logic [4:0] raddr_i;
    logic [31:0] data_i;
    logic [31:0] excepttype_i;
    logic [5:0] int_i;
    logic [31:0] current_inst_addr_i;
    logic is_in_delayslot_i;
    wire [31:0] data_o_ref;
    wire [31:0] data_o_dut;
    wire [31:0] count_o_ref;
    wire [31:0] count_o_dut;
    wire [31:0] compare_o_ref;
    wire [31:0] compare_o_dut;
    wire [31:0] status_o_ref;
    wire [31:0] status_o_dut;
    wire [31:0] cause_o_ref;
    wire [31:0] cause_o_dut;
    wire [31:0] epc_o_ref;
    wire [31:0] epc_o_dut;
    wire [31:0] config_o_ref;
    wire [31:0] config_o_dut;
    wire [31:0] prid_o_ref;
    wire [31:0] prid_o_dut;
    wire timer_int_o_ref;
    wire timer_int_o_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (data_o_ref !== data_o_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (count_o_ref !== count_o_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (compare_o_ref !== compare_o_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (status_o_ref !== status_o_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (cause_o_ref !== cause_o_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (epc_o_ref !== epc_o_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (config_o_ref !== config_o_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (prid_o_ref !== prid_o_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (timer_int_o_ref !== timer_int_o_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst(rst),
        .we_i(we_i),
        .waddr_i(waddr_i),
        .raddr_i(raddr_i),
        .data_i(data_i),
        .excepttype_i(excepttype_i),
        .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_ref),
        .count_o(count_o_ref),
        .compare_o(compare_o_ref),
        .status_o(status_o_ref),
        .cause_o(cause_o_ref),
        .epc_o(epc_o_ref),
        .config_o(config_o_ref),
        .prid_o(prid_o_ref),
        .timer_int_o(timer_int_o_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst(rst),
        .we_i(we_i),
        .waddr_i(waddr_i),
        .raddr_i(raddr_i),
        .data_i(data_i),
        .excepttype_i(excepttype_i),
        .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_dut),
        .count_o(count_o_dut),
        .compare_o(compare_o_dut),
        .status_o(status_o_dut),
        .cause_o(cause_o_dut),
        .epc_o(epc_o_dut),
        .config_o(config_o_dut),
        .prid_o(prid_o_dut),
        .timer_int_o(timer_int_o_dut)
    );

    initial begin
rst=1; repeat (3) @(posedge clk); #1 check(); rst=0;
    repeat (1000) begin
        @(negedge clk); #1; we_i=$urandom&1; waddr_i=$urandom&31; raddr_i=$urandom&31; data_i=$urandom;
        excepttype_i=({$urandom,$urandom}%20); int_i=$urandom; current_inst_addr_i=$urandom;
        is_in_delayslot_i=$urandom&1; #1 check(); @(posedge clk); #1 check();
    end
        $display("Mismatches: %0d in %0d samples", errors, samples);
        if (errors) $display("First mismatch at %0t", first_err);
        $finish;
    end

    initial begin
        #100000;
        $display("TIMEOUT");
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end
endmodule
