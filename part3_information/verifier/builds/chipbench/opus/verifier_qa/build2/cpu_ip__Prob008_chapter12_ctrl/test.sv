`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic stallreq_from_if;
    logic stallreq_from_id;
    logic stallreq_from_ex;
    logic stallreq_from_mem;
    wire [31:0] new_pc_ref;
    wire [31:0] new_pc_dut;
    wire flush_ref;
    wire flush_dut;
    wire [5:0] stall_ref;
    wire [5:0] stall_dut;

    function automatic logic [31:0] rexc();
        case ($urandom_range(0, 5))
            0: rexc = 32'h1; 1: rexc = 32'h8; 2: rexc = 32'ha;
            3: rexc = 32'hd; 4: rexc = 32'hc; default: rexc = 32'he;
        endcase
    endfunction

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

    int clocks = 0;
    int errors = 0;
    int errors_new_pc = 0;
    int errortime_new_pc = 0;
    int errors_flush = 0;
    int errortime_flush = 0;
    int errors_stall = 0;
    int errortime_stall = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (new_pc_ref !== (new_pc_ref ^ new_pc_dut ^ new_pc_ref)) begin
            if (errors_new_pc == 0) errortime_new_pc = $time;
            errors_new_pc++;
            mm = 1;
        end
        if (flush_ref !== (flush_ref ^ flush_dut ^ flush_ref)) begin
            if (errors_flush == 0) errortime_flush = $time;
            errors_flush++;
            mm = 1;
        end
        if (stall_ref !== (stall_ref ^ stall_dut ^ stall_ref)) begin
            if (errors_stall == 0) errortime_stall = $time;
            errors_stall++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst = 1; excepttype_i = 0; cp0_epc_i = 0;
        {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = 4'b0;
        // reset with everything else active
        for (int k = 0; k < 16; k++) @(posedge clk) begin
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= k[3:0];
            excepttype_i <= (k[0]) ? rexc() : 32'h0; cp0_epc_i <= $urandom;
        end
        @(posedge clk) rst <= 0;
        // every stall-request combination without exception, and with each exception
        for (int e = 0; e < 7; e++)
            for (int k = 0; k < 16; k++) @(posedge clk) begin
                {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= k[3:0];
                case (e)
                    0: excepttype_i <= 32'h0; 1: excepttype_i <= 32'h1; 2: excepttype_i <= 32'h8;
                    3: excepttype_i <= 32'ha; 4: excepttype_i <= 32'hd; 5: excepttype_i <= 32'hc;
                    default: excepttype_i <= 32'he;
                endcase
                cp0_epc_i <= $urandom;
            end
        // random
        repeat (1500) @(posedge clk) begin
            rst <= ($urandom_range(0, 19) == 0);
            excepttype_i <= ($urandom_range(0, 1)) ? 32'h0 : rexc();
            cp0_epc_i <= $urandom;
            stallreq_from_if  <= ($urandom_range(0, 99) < 30);
            stallreq_from_id  <= ($urandom_range(0, 99) < 30);
            stallreq_from_ex  <= ($urandom_range(0, 99) < 30);
            stallreq_from_mem <= ($urandom_range(0, 99) < 30);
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

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
