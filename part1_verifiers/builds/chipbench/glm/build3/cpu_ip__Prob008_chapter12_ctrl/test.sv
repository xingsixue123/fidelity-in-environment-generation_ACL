`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst,
    output logic [31:0] excepttype_i,
    output logic [31:0] cp0_epc_i,
    output logic stallreq_from_if,
    output logic stallreq_from_id,
    output logic stallreq_from_ex,
    output logic stallreq_from_mem
);
    initial begin
        excepttype_i = 32'b0;
        cp0_epc_i = 32'b0;
        stallreq_from_if = 1'b0;
        stallreq_from_id = 1'b0;
        stallreq_from_ex = 1'b0;
        stallreq_from_mem = 1'b0;
        rst = 1'b1;
        @(posedge clk);
        rst = 1'b0;
        repeat (400) begin
            @(posedge clk);
            excepttype_i = $urandom();
            cp0_epc_i = $urandom();
            stallreq_from_if = $urandom_range(0, 1);
            stallreq_from_id = $urandom_range(0, 1);
            stallreq_from_ex = $urandom_range(0, 1);
            stallreq_from_mem = $urandom_range(0, 1);
        end
        rst = 1'b1;
        @(posedge clk);
        rst = 1'b0;
        repeat (50) begin
            @(posedge clk);
            excepttype_i = $urandom();
            cp0_epc_i = $urandom();
            stallreq_from_if = $urandom_range(0, 1);
            stallreq_from_id = $urandom_range(0, 1);
            stallreq_from_ex = $urandom_range(0, 1);
            stallreq_from_mem = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;


    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic stallreq_from_if;
    logic stallreq_from_id;
    logic stallreq_from_ex;
    logic stallreq_from_mem;
    logic [31:0] new_pc;
    logic flush;
    logic [5:0] stall;
    logic [31:0] new_pc_ref;
    logic flush_ref;
    logic [5:0] stall_ref;
    logic [31:0] new_pc_dut;
    logic flush_dut;
    logic [5:0] stall_dut;


    stimulus_gen stim1 (
        .clk,
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem)

    );

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref),
        .flush(flush_ref),
        .stall(stall_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut),
        .flush(flush_dut),
        .stall(stall_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(new_pc_ref === new_pc_dut && flush_ref === flush_dut && stall_ref === stall_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
