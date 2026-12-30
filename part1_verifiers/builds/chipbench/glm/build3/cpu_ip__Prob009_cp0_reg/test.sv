`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst,
    output logic we_i,
    output logic [4:0] waddr_i,
    output logic [4:0] raddr_i,
    output logic [31:0] data_i,
    output logic [31:0] excepttype_i,
    output logic [5:0] int_i,
    output logic [31:0] current_inst_addr_i,
    output logic is_in_delayslot_i
);
    initial begin
        we_i = 1'b0;
        waddr_i = 5'b0;
        raddr_i = 5'b0;
        data_i = 32'b0;
        excepttype_i = 32'b0;
        int_i = 6'b0;
        current_inst_addr_i = 32'b0;
        is_in_delayslot_i = 1'b0;
        rst = 1'b1;
        @(posedge clk);
        rst = 1'b0;
        repeat (400) begin
            @(posedge clk);
            we_i = $urandom_range(0, 1);
            waddr_i = $urandom_range(0, 31);
            raddr_i = $urandom_range(0, 31);
            data_i = $urandom();
            excepttype_i = $urandom();
            int_i = $urandom_range(0, 63);
            current_inst_addr_i = $urandom();
            is_in_delayslot_i = $urandom_range(0, 1);
        end
        rst = 1'b1;
        @(posedge clk);
        rst = 1'b0;
        repeat (50) begin
            @(posedge clk);
            we_i = $urandom_range(0, 1);
            waddr_i = $urandom_range(0, 31);
            raddr_i = $urandom_range(0, 31);
            data_i = $urandom();
            excepttype_i = $urandom();
            int_i = $urandom_range(0, 63);
            current_inst_addr_i = $urandom();
            is_in_delayslot_i = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;


    logic we_i;
    logic [4:0] waddr_i;
    logic [4:0] raddr_i;
    logic [31:0] data_i;
    logic [31:0] excepttype_i;
    logic [5:0] int_i;
    logic [31:0] current_inst_addr_i;
    logic is_in_delayslot_i;
    logic [31:0] data_o;
    logic [31:0] count_o;
    logic [31:0] compare_o;
    logic [31:0] status_o;
    logic [31:0] cause_o;
    logic [31:0] epc_o;
    logic [31:0] config_o;
    logic [31:0] prid_o;
    logic timer_int_o;
    logic [31:0] data_o_ref;
    logic [31:0] count_o_ref;
    logic [31:0] compare_o_ref;
    logic [31:0] status_o_ref;
    logic [31:0] cause_o_ref;
    logic [31:0] epc_o_ref;
    logic [31:0] config_o_ref;
    logic [31:0] prid_o_ref;
    logic timer_int_o_ref;
    logic [31:0] data_o_dut;
    logic [31:0] count_o_dut;
    logic [31:0] compare_o_dut;
    logic [31:0] status_o_dut;
    logic [31:0] cause_o_dut;
    logic [31:0] epc_o_dut;
    logic [31:0] config_o_dut;
    logic [31:0] prid_o_dut;
    logic timer_int_o_dut;


    stimulus_gen stim1 (
        .clk,
        .rst(rst),
        .we_i(we_i),
        .waddr_i(waddr_i),
        .raddr_i(raddr_i),
        .data_i(data_i),
        .excepttype_i(excepttype_i),
        .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i)

    );

    RefModule good1 (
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

    TopModule top_module1 (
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

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(data_o_ref === data_o_dut && count_o_ref === count_o_dut && compare_o_ref === compare_o_dut && status_o_ref === status_o_dut && cause_o_ref === cause_o_dut && epc_o_ref === epc_o_dut && config_o_ref === config_o_dut && prid_o_ref === prid_o_dut && timer_int_o_ref === timer_int_o_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
