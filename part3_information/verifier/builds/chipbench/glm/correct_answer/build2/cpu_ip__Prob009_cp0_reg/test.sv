`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    reg clk;
    reg rst;
    logic we_i;
    logic [5-1:0] waddr_i;
    logic [5-1:0] raddr_i;
    logic [32-1:0] data_i;
    logic [32-1:0] excepttype_i;
    logic [6-1:0] int_i;
    logic [32-1:0] current_inst_addr_i;
    logic is_in_delayslot_i;
    logic [32-1:0] data_o_ref, data_o_dut;
    logic [32-1:0] count_o_ref, count_o_dut;
    logic [32-1:0] compare_o_ref, compare_o_dut;
    logic [32-1:0] status_o_ref, status_o_dut;
    logic [32-1:0] cause_o_ref, cause_o_dut;
    logic [32-1:0] epc_o_ref, epc_o_dut;
    logic [32-1:0] config_o_ref, config_o_dut;
    logic [32-1:0] prid_o_ref, prid_o_dut;
    logic timer_int_o_ref, timer_int_o_dut;
    initial begin clk = 1'b0; forever #5 clk = ~clk; end

    task drive_inputs;
        begin
            we_i = $urandom & 1'b1;
            waddr_i = $urandom;
            raddr_i = $urandom;
            data_i = $urandom;
            excepttype_i = $urandom;
            int_i = $urandom;
            current_inst_addr_i = $urandom;
            is_in_delayslot_i = $urandom & 1'b1;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref, timer_int_o_ref}) !== ({data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut, timer_int_o_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask

    always @(posedge clk or negedge clk) take_sample;



    RefModule reference (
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

    TopModule candidate (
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
        errors = 0;
        samples = 0;
    iteration = 0;
        we_i = 1'b0;
        waddr_i = '0;
        raddr_i = '0;
        data_i = '0;
        excepttype_i = '0;
        int_i = '0;
        current_inst_addr_i = '0;
        is_in_delayslot_i = 1'b0;
        rst = 1'b1;
        repeat (5) @(posedge clk);
        rst = 1'b0;
        repeat (10000) begin
            iteration = iteration + 1;
            if ((iteration % 97) == 0) begin
                rst = 1'b1;
            end else begin
                rst = 1'b0;
            end
            @(negedge clk);
            drive_inputs;
            #1;
            take_sample;
        end
        #10;
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule

