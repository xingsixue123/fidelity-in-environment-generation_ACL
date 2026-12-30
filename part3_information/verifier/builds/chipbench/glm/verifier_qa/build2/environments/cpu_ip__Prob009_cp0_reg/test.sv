`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst = 0;
    reg  we_i = 0;
    reg [4:0] waddr_i = 0;
    reg [4:0] raddr_i = 0;
    reg [31:0] data_i = 0;
    reg [31:0] excepttype_i = 0;
    reg [5:0] int_i = 0;
    reg [31:0] current_inst_addr_i = 0;
    reg  is_in_delayslot_i = 0;
        wire [31:0] ref_data_o;
    wire [31:0] dut_data_o;
    wire [31:0] ref_count_o;
    wire [31:0] dut_count_o;
    wire [31:0] ref_compare_o;
    wire [31:0] dut_compare_o;
    wire [31:0] ref_status_o;
    wire [31:0] dut_status_o;
    wire [31:0] ref_cause_o;
    wire [31:0] dut_cause_o;
    wire [31:0] ref_epc_o;
    wire [31:0] dut_epc_o;
    wire [31:0] ref_config_o;
    wire [31:0] dut_config_o;
    wire [31:0] ref_prid_o;
    wire [31:0] dut_prid_o;
    wire  ref_timer_int_o;
    wire  dut_timer_int_o;

        RefModule ref_i (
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

        TopModule dut_i (
            .rst(rst),
        .we_i(we_i),
        .waddr_i(waddr_i),
        .raddr_i(raddr_i),
        .data_i(data_i),
        .excepttype_i(excepttype_i),
        .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(dut_data_o),
        .count_o(dut_count_o),
        .compare_o(dut_compare_o),
        .status_o(dut_status_o),
        .cause_o(dut_cause_o),
        .epc_o(dut_epc_o),
        .config_o(dut_config_o),
        .prid_o(dut_prid_o),
        .timer_int_o(dut_timer_int_o)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_data_o === 32'hx) && ref_data_o !== dut_data_o) stats_errors = stats_errors + 1;
        if (!(ref_count_o === 32'hx) && ref_count_o !== dut_count_o) stats_errors = stats_errors + 1;
        if (!(ref_compare_o === 32'hx) && ref_compare_o !== dut_compare_o) stats_errors = stats_errors + 1;
        if (!(ref_status_o === 32'hx) && ref_status_o !== dut_status_o) stats_errors = stats_errors + 1;
        if (!(ref_cause_o === 32'hx) && ref_cause_o !== dut_cause_o) stats_errors = stats_errors + 1;
        if (!(ref_epc_o === 32'hx) && ref_epc_o !== dut_epc_o) stats_errors = stats_errors + 1;
        if (!(ref_config_o === 32'hx) && ref_config_o !== dut_config_o) stats_errors = stats_errors + 1;
        if (!(ref_prid_o === 32'hx) && ref_prid_o !== dut_prid_o) stats_errors = stats_errors + 1;
        if (!(ref_timer_int_o === 1'bx) && ref_timer_int_o !== dut_timer_int_o) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst = 1; we_i = 0; waddr_i = 0; raddr_i = 0; data_i = 0; excepttype_i = 0;
    int_i = 0; current_inst_addr_i = 0; is_in_delayslot_i = 0;
    repeat (4) @(posedge clk);
    #2 rst = 0;
    repeat (500) begin
        #10 begin
            we_i = ($urandom & 7) == 0;
            waddr_i = $urandom_range(9, 16);
            if (waddr_i == 5'd13) waddr_i = 5'd12;
            raddr_i = $urandom_range(9, 16);
            data_i = $urandom;
            case ($urandom_range(0, 7))
                0: excepttype_i = 32'h1;
                1: excepttype_i = 32'h8;
                2: excepttype_i = 32'ha;
                3: excepttype_i = 32'hc;
                4: excepttype_i = 32'hd;
                5: excepttype_i = 32'he;
                default: excepttype_i = 0;
            endcase
            current_inst_addr_i = $urandom;
            is_in_delayslot_i = $urandom;
        end
    end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
