`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_new_pc = 0;
    int errortime_new_pc = 0;
    int errors_flush = 0;
    int errortime_flush = 0;
    int errors_stall = 0;
    int errortime_stall = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic stallreq_from_if;
    logic stallreq_from_id;
    logic stallreq_from_ex;
    logic stallreq_from_mem;
    logic [31:0] new_pc_ref;
    logic [31:0] new_pc_dut;
    logic flush_ref;
    logic flush_dut;
    logic [5:0] stall_ref;
    logic [5:0] stall_dut;

    logic [31:0] exc [0:5];
    initial begin
        exc[0] = 32'h1; exc[1] = 32'h8; exc[2] = 32'ha; exc[3] = 32'hd; exc[4] = 32'hc; exc[5] = 32'he;
    end

    RefModule good1 (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref),
        .flush(flush_ref),
        .stall(stall_ref) );

    TopModule top_module1 (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut),
        .flush(flush_dut),
        .stall(stall_dut) );

    wire tb_match = (new_pc_ref === (new_pc_ref ^ new_pc_dut ^ new_pc_ref)) && (flush_ref === (flush_ref ^ flush_dut ^ flush_ref)) && (stall_ref === (stall_ref ^ stall_dut ^ stall_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(new_pc_ref === (new_pc_ref ^ new_pc_dut ^ new_pc_ref))) begin
            if (errors_new_pc == 0) errortime_new_pc = $time;
            errors_new_pc++;
        end
        if (!(flush_ref === (flush_ref ^ flush_dut ^ flush_ref))) begin
            if (errors_flush == 0) errortime_flush = $time;
            errors_flush++;
        end
        if (!(stall_ref === (stall_ref ^ stall_dut ^ stall_ref))) begin
            if (errors_stall == 0) errortime_stall = $time;
            errors_stall++;
        end
    end

    initial begin
        rst <= 1'b1; excepttype_i <= 32'h0; cp0_epc_i <= 32'h0;
        {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= 4'b0;
        @(posedge clk); @(posedge clk) rst <= 1'b0;
        // each exception type, each stall-request combination, with and without reset
        for (int r = 1; r >= 0; r--)
            for (int e = 0; e < 7; e++)
                for (int s = 0; s < 16; s++) @(posedge clk) begin
                    rst <= r[0];
                    excepttype_i <= (e == 6) ? 32'h0 : exc[e];
                    cp0_epc_i <= $urandom;
                    {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= s[3:0];
                end
        repeat (1500) @(posedge clk) begin
            rst <= ($urandom % 8 == 0);
            excepttype_i <= ($urandom % 2) ? 32'h0 : exc[$urandom % 6];
            cp0_epc_i <= $urandom;
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= ($urandom % 3 == 0) ? 4'b0 : 4'($urandom);
        end
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_new_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "new_pc", errors_new_pc, errortime_new_pc);
        else $display("Hint: Output '%s' has no mismatches.", "new_pc");
        if (errors_flush) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flush", errors_flush, errortime_flush);
        else $display("Hint: Output '%s' has no mismatches.", "flush");
        if (errors_stall) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "stall", errors_stall, errortime_stall);
        else $display("Hint: Output '%s' has no mismatches.", "stall");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
