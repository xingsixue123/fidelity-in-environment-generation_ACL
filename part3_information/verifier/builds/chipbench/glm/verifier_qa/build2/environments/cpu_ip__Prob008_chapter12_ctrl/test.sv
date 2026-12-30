`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst = 0;
    reg [31:0] excepttype_i = 0;
    reg [31:0] cp0_epc_i = 0;
    reg  stallreq_from_if = 0;
    reg  stallreq_from_id = 0;
    reg  stallreq_from_ex = 0;
    reg  stallreq_from_mem = 0;
        wire [31:0] ref_new_pc;
    wire [31:0] dut_new_pc;
    wire  ref_flush;
    wire  dut_flush;
    wire [5:0] ref_stall;
    wire [5:0] dut_stall;

        RefModule ref_i (
            .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(ref_new_pc),
        .flush(ref_flush),
        .stall(ref_stall)
        );

        TopModule dut_i (
            .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(dut_new_pc),
        .flush(dut_flush),
        .stall(dut_stall)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_new_pc === 32'hx) && ref_new_pc !== dut_new_pc) stats_errors = stats_errors + 1;
        if (!(ref_flush === 1'bx) && ref_flush !== dut_flush) stats_errors = stats_errors + 1;
        if (!(ref_stall === 6'hx) && ref_stall !== dut_stall) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


integer pick;
initial begin
    rst = 1; excepttype_i = 0; cp0_epc_i = 0; stallreq_from_if = 0; stallreq_from_id = 0;
    stallreq_from_ex = 0; stallreq_from_mem = 0;
    repeat (4) @(posedge clk);
    #2 rst = 0;
    repeat (500) begin
        #10 begin
            pick = $urandom_range(0, 9);
            case (pick)
                0: excepttype_i = 32'h1;
                1: excepttype_i = 32'h8;
                2: excepttype_i = 32'ha;
                3: excepttype_i = 32'hc;
                4: excepttype_i = 32'hd;
                5: excepttype_i = 32'he;
                default: excepttype_i = 0;
            endcase
            cp0_epc_i = $urandom;
            stallreq_from_if = $urandom; stallreq_from_id = $urandom;
            stallreq_from_ex = $urandom; stallreq_from_mem = $urandom;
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
