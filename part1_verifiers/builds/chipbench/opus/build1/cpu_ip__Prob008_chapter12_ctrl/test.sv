`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic stallreq_from_if;
    logic stallreq_from_id;
    logic stallreq_from_ex;
    logic stallreq_from_mem;
    wire  [31:0] new_pc_ref;
    wire  [31:0] new_pc_dut;
    wire  flush_ref;
    wire  flush_dut;
    wire  [5:0] stall_ref;
    wire  [5:0] stall_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_new_pc = 0, errt_new_pc = 0;
    integer err_flush = 0, errt_flush = 0;
    integer err_stall = 0, errt_stall = 0;

    RefModule  good1 (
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

    TopModule  top_module1 (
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

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (new_pc_ref !== (new_pc_ref ^ new_pc_dut ^ new_pc_ref)) begin   // reference X bits = don't care
                if (err_new_pc == 0) errt_new_pc = $time;
                err_new_pc = err_new_pc + 1;
                bad = 1'b1;
            end
            if (flush_ref !== (flush_ref ^ flush_dut ^ flush_ref)) begin   // reference X bits = don't care
                if (err_flush == 0) errt_flush = $time;
                err_flush = err_flush + 1;
                bad = 1'b1;
            end
            if (stall_ref !== (stall_ref ^ stall_dut ^ stall_ref)) begin   // reference X bits = don't care
                if (err_stall == 0) errt_stall = $time;
                err_stall = err_stall + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    initial begin : stimulus

        integer i;
        reg [31:0] codes [0:7];
        codes[0] = 32'h1; codes[1] = 32'h8; codes[2] = 32'ha; codes[3] = 32'hd;
        codes[4] = 32'hc; codes[5] = 32'he; codes[6] = 32'h0; codes[7] = 32'h0;
        rst = 1; excepttype_i = 0; cp0_epc_i = 0;
        {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = 4'b0;
        // reset with every other input combination
        for (i = 0; i < 64; i = i + 1) begin
            @(negedge clk);
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = i[3:0];
            excepttype_i = codes[i % 8] | ((i[5:4] == 3) ? $urandom : 0); cp0_epc_i = $urandom;
        end
        rst = 0;
        // every exception code (and no exception) with every stall-request combination
        for (i = 0; i < 128; i = i + 1) begin
            @(negedge clk);
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = i[3:0];
            excepttype_i = codes[i[6:4]]; cp0_epc_i = $urandom;
        end
        repeat (2000) begin
            @(negedge clk);
            rst = ($urandom % 16 == 0);
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = $urandom;
            cp0_epc_i = $urandom;
            case ($urandom % 4)
                0, 1: excepttype_i = 0;
                2: excepttype_i = codes[$urandom % 6];
                default: excepttype_i = ($urandom % 2) ? $urandom : ($urandom % 16);   // other (unlisted) values
            endcase
        end
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_new_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "new_pc", err_new_pc, errt_new_pc);
        else $display("Hint: Output '%s' has no mismatches.", "new_pc");
        if (err_flush) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flush", err_flush, errt_flush);
        else $display("Hint: Output '%s' has no mismatches.", "flush");
        if (err_stall) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "stall", err_stall, errt_stall);
        else $display("Hint: Output '%s' has no mismatches.", "stall");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
