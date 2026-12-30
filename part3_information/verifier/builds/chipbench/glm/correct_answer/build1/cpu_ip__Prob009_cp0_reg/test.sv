`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst;
    logic we_i;
    logic [4:0] waddr_i;
    logic [4:0] raddr_i;
    logic [31:0] data_i;
    logic [31:0] excepttype_i;
    logic [5:0] int_i;
    logic [31:0] current_inst_addr_i;
    logic is_in_delayslot_i;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire [31:0] ref_data_o;
    wire [31:0] cand_data_o;
    wire [31:0] ref_count_o;
    wire [31:0] cand_count_o;
    wire [31:0] ref_compare_o;
    wire [31:0] cand_compare_o;
    wire [31:0] ref_status_o;
    wire [31:0] cand_status_o;
    wire [31:0] ref_cause_o;
    wire [31:0] cand_cause_o;
    wire [31:0] ref_epc_o;
    wire [31:0] cand_epc_o;
    wire [31:0] ref_config_o;
    wire [31:0] cand_config_o;
    wire [31:0] ref_prid_o;
    wire [31:0] cand_prid_o;
    wire  ref_timer_int_o;
    wire  cand_timer_int_o;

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
        .data_o(ref_data_o),
        .count_o(ref_count_o),
        .compare_o(ref_compare_o),
        .status_o(ref_status_o),
        .cause_o(ref_cause_o),
        .epc_o(ref_epc_o),
        .config_o(ref_config_o),
        .prid_o(ref_prid_o),
        .timer_int_o(ref_timer_int_o)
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
        .data_o(cand_data_o),
        .count_o(cand_count_o),
        .compare_o(cand_compare_o),
        .status_o(cand_status_o),
        .cause_o(cand_cause_o),
        .epc_o(cand_epc_o),
        .config_o(cand_config_o),
        .prid_o(cand_prid_o),
        .timer_int_o(cand_timer_int_o)
    );

    initial rst = 1'b1;
    initial we_i = '0;
    initial waddr_i = '0;
    initial raddr_i = '0;
    initial data_i = '0;
    initial excepttype_i = '0;
    initial int_i = '0;
    initial current_inst_addr_i = '0;
    initial is_in_delayslot_i = '0;

    task automatic randomize_inputs(input integer step);
        begin
            we_i = $urandom & 1;
            waddr_i = $urandom % (2 ** (4 + 1));
            raddr_i = $urandom % (2 ** (4 + 1));
            data_i = $urandom % (2 ** (31 + 1));
            excepttype_i = $urandom % (2 ** (31 + 1));
            int_i = $urandom % (2 ** (5 + 1));
            current_inst_addr_i = $urandom % (2 ** (31 + 1));
            is_in_delayslot_i = $urandom & 1;
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_data_o !== cand_data_o || ref_count_o !== cand_count_o || ref_compare_o !== cand_compare_o || ref_status_o !== cand_status_o || ref_cause_o !== cand_cause_o || ref_epc_o !== cand_epc_o || ref_config_o !== cand_config_o || ref_prid_o !== cand_prid_o || ref_timer_int_o !== cand_timer_int_o) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge clk);
        rst = 1'b0;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge clk);
            #1;
            randomize_inputs(cycle);
            if (cycle % 97 == 96) rst = 1'b1;
            if (cycle % 97 == 0 && cycle != 0) rst = 1'b0;
            #(10 - 2);
        end
        #20;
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
