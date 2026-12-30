`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic        stallreq_from_if;
    logic        stallreq_from_id;
    logic        stallreq_from_ex;
    logic        stallreq_from_mem;

    wire [31:0] new_pc_ref;
    wire        flush_ref;
    wire [5:0]  stall_ref;
    wire [31:0] new_pc_dut;
    wire        flush_dut;
    wire [5:0]  stall_dut;

    RefModule good1 (
        .rst               (rst),
        .excepttype_i      (excepttype_i),
        .cp0_epc_i         (cp0_epc_i),
        .stallreq_from_if  (stallreq_from_if),
        .stallreq_from_id  (stallreq_from_id),
        .stallreq_from_ex  (stallreq_from_ex),
        .stallreq_from_mem (stallreq_from_mem),
        .new_pc            (new_pc_ref),
        .flush             (flush_ref),
        .stall             (stall_ref)
    );

    TopModule top_module1 (
        .rst               (rst),
        .excepttype_i      (excepttype_i),
        .cp0_epc_i         (cp0_epc_i),
        .stallreq_from_if  (stallreq_from_if),
        .stallreq_from_id  (stallreq_from_id),
        .stallreq_from_ex  (stallreq_from_ex),
        .stallreq_from_mem (stallreq_from_mem),
        .new_pc            (new_pc_dut),
        .flush             (flush_dut),
        .stall             (stall_dut)
    );

    wire [38:0] ref_vec = {new_pc_ref, flush_ref, stall_ref};
    wire [38:0] dut_vec = {new_pc_dut, flush_dut, stall_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    reg [31:0] EXCEPT_LIST [0:6];

    integer r, e, s, seed;

    initial begin
        EXCEPT_LIST[0] = 32'h0000_0000;
        EXCEPT_LIST[1] = 32'h0000_0001;
        EXCEPT_LIST[2] = 32'h0000_0008;
        EXCEPT_LIST[3] = 32'h0000_000a;
        EXCEPT_LIST[4] = 32'h0000_000c;
        EXCEPT_LIST[5] = 32'h0000_000d;
        EXCEPT_LIST[6] = 32'h0000_000e;
        seed = 32'h8888_1234;
        rst = 1'b1; excepttype_i = 32'd0; cp0_epc_i = 32'd0;
        stallreq_from_if = 1'b0; stallreq_from_id = 1'b0;
        stallreq_from_ex = 1'b0; stallreq_from_mem = 1'b0;

        // Exhaustive combinations of rst (2) x defined excepttypes (7) x all stallreq patterns (16)
        for (r = 0; r < 2; r = r + 1) begin
            for (e = 0; e < 7; e = e + 1) begin
                for (s = 0; s < 16; s = s + 1) begin
                    @(posedge clk);
                    rst               <= r[0];
                    excepttype_i      <= EXCEPT_LIST[e];
                    cp0_epc_i         <= $random(seed);
                    {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} <= s[3:0];
                end
            end
        end

        // Random stress over defined exception codes and stall requests
        repeat (300) begin
            @(posedge clk);
            rst               <= (($unsigned($random(seed))) % 8) == 0;
            excepttype_i      <= EXCEPT_LIST[($unsigned($random(seed))) % 7];
            cp0_epc_i         <= $random(seed);
            {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} <= $random(seed);
        end

        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
