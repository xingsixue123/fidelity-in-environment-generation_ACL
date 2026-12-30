`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst;
    reg  [31:0] excepttype_i;
    reg  [31:0] cp0_epc_i;
    reg  stallreq_from_if;
    reg  stallreq_from_id;
    reg  stallreq_from_ex;
    reg  stallreq_from_mem;
    wire [31:0] new_pc_ref;
    wire [31:0] new_pc_dut;
    wire flush_ref;
    wire flush_dut;
    wire [5:0] stall_ref;
    wire [5:0] stall_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_new_pc = 0, errt_new_pc = 0;
    reg en_new_pc = 1'b1;     // per-output compare enable
    integer err_flush = 0, errt_flush = 0;
    reg en_flush = 1'b1;     // per-output compare enable
    integer err_stall = 0, errt_stall = 0;
    reg en_stall = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable

    RefModule good1 (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
    TopModule top_module1 (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_new_pc && (new_pc_ref !== (new_pc_ref ^ new_pc_dut ^ new_pc_ref))) begin
                    if (err_new_pc == 0) errt_new_pc = $time;
                    err_new_pc = err_new_pc + 1; bad = 1'b1;
                end
                if (en_flush && (flush_ref !== (flush_ref ^ flush_dut ^ flush_ref))) begin
                    if (err_flush == 0) errt_flush = $time;
                    err_flush = err_flush + 1; bad = 1'b1;
                end
                if (en_stall && (stall_ref !== (stall_ref ^ stall_dut ^ stall_ref))) begin
                    if (err_stall == 0) errt_stall = $time;
                    err_stall = err_stall + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    reg [31:0] codes [0:7];
    initial begin
        codes[0] = 32'h1; codes[1] = 32'h8; codes[2] = 32'ha; codes[3] = 32'hd;
        codes[4] = 32'hc; codes[5] = 32'he; codes[6] = 32'h0; codes[7] = 32'h0;
        // exhaustive over the stall requests x listed exception codes x rst
        for (i = 0; i < 256; i = i + 1) begin
            {rst, stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = i[4:0];
            excepttype_i = codes[i[7:5]];
            cp0_epc_i = $random;
            #5 check(); #5;
        end
        for (i = 0; i < 3000; i = i + 1) begin
            rst = (({$random} % 10) == 0);
            {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = $random;
            case ({$random} % 4)
                0, 1: excepttype_i = codes[{$random} % 8];
                2:    excepttype_i = {$random} % 16;
                default: excepttype_i = $random;
            endcase
            cp0_epc_i = $random;
            #5 check(); #5;
        end
        $finish;
    end


    final begin
        if (err_new_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "new_pc", err_new_pc, errt_new_pc);
        else $display("Hint: Output '%s' has no mismatches.", "new_pc");
        if (err_flush) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flush", err_flush, errt_flush);
        else $display("Hint: Output '%s' has no mismatches.", "flush");
        if (err_stall) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "stall", err_stall, errt_stall);
        else $display("Hint: Output '%s' has no mismatches.", "stall");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
