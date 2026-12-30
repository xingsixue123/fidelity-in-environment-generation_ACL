`timescale 1 ps/1 ps

// Memory / bus model, one per CPU instance (identical behaviour for identical bus traffic).
//  - read request : readM == 1            -> drives data = mem[address]
//  - write request: readM == 0 and the CPU drives the data bus (data !== 16'hzzzz)
//  - inputReady = request && (cycles the request has been waiting >= L(n)), L(n) in {1,2,3} chosen by the
//    transaction index n, so inputReady is low in the first cycle of every request and high for one cycle.
//  - the clock edge with inputReady=1 completes the transaction (write: mem[address] <= data).
// Every completed transaction is logged (rw, address, data, num_inst), and so is every cycle in which
// output_port is not 16'bz (sampled 1 ps before each posedge).
module tb_cpu_mem (
    input         clk,
    input         readM,
    input  [15:0] address,
    inout  [15:0] data,
    output        inputReady,
    input  [15:0] num_inst,
    input  [15:0] output_port
);
    reg  [15:0] mem [0:65535];
    integer     wait_cnt = 0;
    integer     ntx = 0;
    integer     nout = 0;
    reg         lg_wr   [0:4095];
    reg  [15:0] lg_addr [0:4095];
    reg  [15:0] lg_data [0:4095];
    reg  [15:0] lg_ni   [0:4095];
    reg  [15:0] out_log [0:4095];

    wire req_rd = (readM === 1'b1);
    wire req_wr = (readM === 1'b0) && (data !== 16'hzzzz);
    wire req    = req_rd || req_wr;

    function integer lat_of(input integer n);
        lat_of = 1 + (((n * 37) + ((n / 8) * 11) + 5) % 3);
    endfunction

    assign inputReady = req && (wait_cnt >= lat_of(ntx));
    assign data = req_rd ? mem[address] : 16'bz;

    // snapshot 1 ps before each posedge
    reg        f_fire = 0, f_wr = 0, f_req = 0, f_out = 0;
    reg [15:0] f_addr, f_data, f_ni, f_outv;
    always @(negedge clk) begin
        #4;
        f_req  = req;
        f_fire = req && inputReady;
        f_wr   = req_wr;
        f_addr = address;
        f_data = data;
        f_ni   = num_inst;
        f_out  = (output_port !== 16'hzzzz);
        f_outv = output_port;
    end

    always @(posedge clk) begin
        if (f_fire) begin
            if (ntx < 4096) begin
                lg_wr[ntx] = f_wr; lg_addr[ntx] = f_addr; lg_data[ntx] = f_data; lg_ni[ntx] = f_ni;
            end
            if (f_wr) mem[f_addr] <= f_data;
            ntx <= ntx + 1;
            wait_cnt <= 0;
        end else if (f_req) wait_cnt <= wait_cnt + 1;
        else wait_cnt <= 0;
        if (f_out) begin
            if (nout < 4096) out_log[nout] = f_outv;
            nout = nout + 1;
        end
    end
endmodule

// Phase A: program without LWD/SWD, compared cycle-exactly 1 ps before every clock edge:
//          readM, address, num_inst, output_port (incl. 16'bz). After the HLT's execute cycle address and
//          num_inst are masked (readM must stay 0, output_port z). Includes an asynchronous reset mid-run.
// Phase B: program with LWD/SWD (memory-access cycle timing is not fixed by the prompt): compared at
//          transaction level only: the sequence of bus transactions (read/write, address, data), num_inst
//          at every instruction fetch, the sequence of output_port values (one per WWD), and no activity
//          after HLT. During reset (both phases): readM=0, num_inst=0, output_port=z.
// BGZ/BLZ are only executed with rs >= 0; RWD/ENI/DSI are not used.
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic reset_n;
    wire        readM_ref, readM_dut, ir_ref, ir_dut;
    wire [15:0] address_ref, address_dut, data_ref, data_dut;
    wire [15:0] num_inst_ref, num_inst_dut, output_port_ref, output_port_dut;

    RefModule good1 (.readM(readM_ref), .address(address_ref), .data(data_ref), .inputReady(ir_ref),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_ref), .output_port(output_port_ref));
    TopModule top_module1 (.readM(readM_dut), .address(address_dut), .data(data_dut), .inputReady(ir_dut),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_dut), .output_port(output_port_dut));

    tb_cpu_mem mref (.clk(clk), .readM(readM_ref), .address(address_ref), .data(data_ref), .inputReady(ir_ref),
        .num_inst(num_inst_ref), .output_port(output_port_ref));
    tb_cpu_mem mdut (.clk(clk), .readM(readM_dut), .address(address_dut), .data(data_dut), .inputReady(ir_dut),
        .num_inst(num_inst_dut), .output_port(output_port_dut));

    integer errors = 0, samples = 0, errortime = 0;
    integer e_rd = 0, t_rd = 0, e_ad = 0, t_ad = 0, e_ni = 0, t_ni = 0, e_op = 0, t_op = 0, e_tx = 0, e_out = 0;
    reg cyc_en = 1;       // phase A: cycle-exact comparison
    reg hlt_seen = 0;     // ref captured HLT at the last fetch edge
    reg halted = 0;       // ref is past the HLT's execute cycle

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin hlt_seen <= 0; halted <= 0; end
        else begin
            if (mref.f_fire && !mref.f_wr && mref.f_addr < 16'h4000 && mref.f_data[15:12] == 4'hF && mref.f_data[5:0] == 6'd29) hlt_seen <= 1;
            if (hlt_seen) halted <= 1;
        end
    end

    task check();
        reg bad, in_rst;
        begin
            bad = 0;
            in_rst = (reset_n === 1'b0);
            if (cyc_en || in_rst) begin
                samples = samples + 1;
                if (readM_ref !== readM_dut) begin bad = 1; if (e_rd == 0) t_rd = $time; e_rd = e_rd + 1; end
                if (!in_rst && !halted && address_ref !== address_dut) begin bad = 1; if (e_ad == 0) t_ad = $time; e_ad = e_ad + 1; end
                if (!halted && num_inst_ref !== num_inst_dut) begin bad = 1; if (e_ni == 0) t_ni = $time; e_ni = e_ni + 1; end
                if (output_port_ref !== output_port_dut) begin bad = 1; if (e_op == 0) t_op = $time; e_op = e_op + 1; end
                if (bad) begin if (errors == 0) errortime = $time; errors = errors + 1; end
            end
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    task ld(input [15:0] a, input [15:0] w);
        begin mref.mem[a] = w; mdut.mem[a] = w; end
    endtask

    task clear_mem();
        integer k;
        begin
            for (k = 0; k < 65536; k = k + 1) begin mref.mem[k] = 16'hF01D; mdut.mem[k] = 16'hF01D; end  // HLT everywhere
        end
    endtask

    task load_prog_A();
        ld(16'h0000, 16'h6012);   // ('LHI', 0, 0, 18)
        ld(16'h0001, 16'h5034);   // ('ORI', 0, 0, 52)
        ld(16'h0002, 16'h6100);   // ('LHI', 1, 0, 0)
        ld(16'h0003, 16'h45fb);   // ('ADI', 1, 1, -5)
        ld(16'h0004, 16'h6200);   // ('LHI', 2, 0, 0)
        ld(16'h0005, 16'h6300);   // ('LHI', 3, 0, 0)
        ld(16'h0006, 16'hf01c);   // ('WWD', 0, 0, 0)
        ld(16'h0007, 16'hf41c);   // ('WWD', 0, 1, 0)
        ld(16'h0008, 16'hf180);   // ('ADD', 2, 0, 1)
        ld(16'h0009, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h000a, 16'hf181);   // ('SUB', 2, 0, 1)
        ld(16'h000b, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h000c, 16'hf182);   // ('AND', 2, 0, 1)
        ld(16'h000d, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h000e, 16'hf183);   // ('ORR', 2, 0, 1)
        ld(16'h000f, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h0010, 16'hf084);   // ('NOT', 2, 0, 0)
        ld(16'h0011, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h0012, 16'hf485);   // ('TCP', 2, 1, 0)
        ld(16'h0013, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h0014, 16'hf086);   // ('SHL', 2, 0, 0)
        ld(16'h0015, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h0016, 16'hf487);   // ('SHR', 2, 1, 0)
        ld(16'h0017, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h0018, 16'hf0c7);   // ('SHR', 3, 0, 0)
        ld(16'h0019, 16'hfc1c);   // ('WWD', 0, 3, 0)
        ld(16'h001a, 16'h5f85);   // ('ORI', 3, 3, 133)
        ld(16'h001b, 16'hfc1c);   // ('WWD', 0, 3, 0)
        ld(16'h001c, 16'h4f7f);   // ('ADI', 3, 3, 127)
        ld(16'h001d, 16'hfc1c);   // ('WWD', 0, 3, 0)
        ld(16'h001e, 16'hffc1);   // ('SUB', 3, 3, 3)
        ld(16'h001f, 16'hfc1c);   // ('WWD', 0, 3, 0)
        ld(16'h0020, 16'hfc85);   // ('TCP', 2, 3, 0)
        ld(16'h0021, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h0022, 16'hf446);   // ('SHL', 1, 1, 0)
        ld(16'h0023, 16'hf41c);   // ('WWD', 0, 1, 0)
        ld(16'h0024, 16'h6180);   // ('LHI', 1, 0, 128)
        ld(16'h0025, 16'hf447);   // ('SHR', 1, 1, 0)
        ld(16'h0026, 16'hf41c);   // ('WWD', 0, 1, 0)
        ld(16'h0027, 16'hf540);   // ('ADD', 1, 1, 1)
        ld(16'h0028, 16'hf41c);   // ('WWD', 0, 1, 0)
        ld(16'h0029, 16'h0103);   // ('BNE', 0, 1, 'b1')
        ld(16'h002a, 16'hf01c);   // ('WWD', 0, 0, 0)
        ld(16'h002b, 16'hf01d);   // ('HLT',)
        ld(16'h002c, 16'h1118);   // ('BEQ', 0, 1, 'bad')
        ld(16'h002d, 16'h1002);   // ('BEQ', 0, 0, 'b2')
        ld(16'h002e, 16'hf01d);   // ('HLT',)
        ld(16'h002f, 16'h6200);   // ('LHI', 2, 0, 0)
        ld(16'h0030, 16'h2814);   // ('BGZ', 2, 0, 'bad')
        ld(16'h0031, 16'h3813);   // ('BLZ', 2, 0, 'bad')
        ld(16'h0032, 16'h4a03);   // ('ADI', 2, 2, 3)
        ld(16'h0033, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h0034, 16'h4aff);   // ('ADI', 2, 2, -1)
        ld(16'h0035, 16'h28fe);   // ('BGZ', 2, 0, 'loop')
        ld(16'h0036, 16'h380e);   // ('BLZ', 2, 0, 'bad')
        ld(16'h0037, 16'h0a0d);   // ('BNE', 2, 2, 'bad')
        ld(16'h0038, 16'h300c);   // ('BLZ', 0, 0, 'bad')
        ld(16'h0039, 16'h2002);   // ('BGZ', 0, 0, 'fwd')
        ld(16'h003a, 16'hf01d);   // ('HLT',)
        ld(16'h003b, 16'h6101);   // ('LHI', 1, 0, 1)
        ld(16'h003c, 16'h4500);   // ('ADI', 1, 1, 0)
        ld(16'h003d, 16'h47fb);   // ('ADI', 3, 1, -5)
        ld(16'h003e, 16'h4f01);   // ('ADI', 3, 3, 1)
        ld(16'h003f, 16'h0dff);   // ('BNE', 3, 1, 'loop2')
        ld(16'h0040, 16'hfc1c);   // ('WWD', 0, 3, 0)
        ld(16'h0041, 16'ha060);   // ('JAL', 'sub')
        ld(16'h0042, 16'hfc1c);   // ('WWD', 0, 3, 0)
        ld(16'h0043, 16'h9070);   // ('JMP', 'part2')
        ld(16'h0044, 16'hf41c);   // ('WWD', 0, 1, 0)
        ld(16'h0045, 16'hf01d);   // ('HLT',)
        ld(16'h0060, 16'hfc1c);   // ('WWD', 0, 3, 0)
        ld(16'h0061, 16'h4001);   // ('ADI', 0, 0, 1)
        ld(16'h0062, 16'hfc19);   // ('JPR', 0, 3, 0)
        ld(16'h0070, 16'h6100);   // ('LHI', 1, 0, 0)
        ld(16'h0071, 16'h457a);   // ('ADI', 1, 1, 122)
        ld(16'h0072, 16'hf49a);   // ('JRL', 2, 1, 0)
        ld(16'h0073, 16'hf01c);   // ('WWD', 0, 0, 0)
        ld(16'h0074, 16'hf41c);   // ('WWD', 0, 1, 0)
        ld(16'h0075, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h0076, 16'h9090);   // ('JMP', 'fin')
        ld(16'h007a, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h007b, 16'h4a00);   // ('ADI', 2, 2, 0)
        ld(16'h007c, 16'hf819);   // ('JPR', 0, 2, 0)
        ld(16'h0090, 16'hfc1c);   // ('WWD', 0, 3, 0)
        ld(16'h0091, 16'h150f);   // ('BEQ', 1, 1, 'fin2')
        ld(16'h0092, 16'hf01d);   // ('HLT',)
        ld(16'h00a0, 16'hf01d);   // ('HLT',)
        ld(16'h00a1, 16'hf01c);   // ('WWD', 0, 0, 0)
        ld(16'h00a2, 16'hf41c);   // ('WWD', 0, 1, 0)
    endtask
    task load_prog_B();
        ld(16'h0000, 16'h6180);   // ('LHI', 1, 0, 128)
        ld(16'h0001, 16'h6000);   // ('LHI', 0, 0, 0)
        ld(16'h0002, 16'h6200);   // ('LHI', 2, 0, 0)
        ld(16'h0003, 16'h6300);   // ('LHI', 3, 0, 0)
        ld(16'h0004, 16'h7400);   // ('LWD', 0, 1, 0)
        ld(16'h0005, 16'hf01c);   // ('WWD', 0, 0, 0)
        ld(16'h0006, 16'h7605);   // ('LWD', 2, 1, 5)
        ld(16'h0007, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h0008, 16'hf200);   // ('ADD', 0, 0, 2)
        ld(16'h0009, 16'h8410);   // ('SWD', 0, 1, 16)
        ld(16'h000a, 16'h7710);   // ('LWD', 3, 1, 16)
        ld(16'h000b, 16'hfc1c);   // ('WWD', 0, 3, 0)
        ld(16'h000c, 16'h86ff);   // ('SWD', 2, 1, -1)
        ld(16'h000d, 16'h74ff);   // ('LWD', 0, 1, -1)
        ld(16'h000e, 16'hf01c);   // ('WWD', 0, 0, 0)
        ld(16'h000f, 16'h4520);   // ('ADI', 1, 1, 32)
        ld(16'h0010, 16'h857f);   // ('SWD', 1, 1, 127)
        ld(16'h0011, 16'h767f);   // ('LWD', 2, 1, 127)
        ld(16'h0012, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h0013, 16'h6180);   // ('LHI', 1, 0, 128)
        ld(16'h0014, 16'h6300);   // ('LHI', 3, 0, 0)
        ld(16'h0015, 16'h4f04);   // ('ADI', 3, 3, 4)
        ld(16'h0016, 16'h7401);   // ('LWD', 0, 1, 1)
        ld(16'h0017, 16'h8440);   // ('SWD', 0, 1, 64)
        ld(16'h0018, 16'hf01c);   // ('WWD', 0, 0, 0)
        ld(16'h0019, 16'h4501);   // ('ADI', 1, 1, 1)
        ld(16'h001a, 16'h4fff);   // ('ADI', 3, 3, -1)
        ld(16'h001b, 16'h2cfb);   // ('BGZ', 3, 0, 'loop')
        ld(16'h001c, 16'h6180);   // ('LHI', 1, 0, 128)
        ld(16'h001d, 16'h7441);   // ('LWD', 0, 1, 65)
        ld(16'h001e, 16'hf01c);   // ('WWD', 0, 0, 0)
        ld(16'h001f, 16'h7443);   // ('LWD', 0, 1, 67)
        ld(16'h0020, 16'hf01c);   // ('WWD', 0, 0, 0)
        ld(16'h0021, 16'h8402);   // ('SWD', 0, 1, 2)
        ld(16'h0022, 16'ha040);   // ('JAL', 'sub')
        ld(16'h0023, 16'hfc1c);   // ('WWD', 0, 3, 0)
        ld(16'h0024, 16'h7706);   // ('LWD', 3, 1, 6)
        ld(16'h0025, 16'hfc19);   // ('JPR', 0, 3, 0)
        ld(16'h0026, 16'hf01d);   // ('HLT',)
        ld(16'h0040, 16'h7602);   // ('LWD', 2, 1, 2)
        ld(16'h0041, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h0042, 16'h8703);   // ('SWD', 3, 1, 3)
        ld(16'h0043, 16'h7403);   // ('LWD', 0, 1, 3)
        ld(16'h0044, 16'hf01c);   // ('WWD', 0, 0, 0)
        ld(16'h0045, 16'hfc19);   // ('JPR', 0, 3, 0)
        ld(16'h0050, 16'hfc1c);   // ('WWD', 0, 3, 0)
        ld(16'h0051, 16'h8707);   // ('SWD', 3, 1, 7)
        ld(16'h0052, 16'h7607);   // ('LWD', 2, 1, 7)
        ld(16'h0053, 16'hfb81);   // ('SUB', 2, 2, 3)
        ld(16'h0054, 16'h1a02);   // ('BEQ', 2, 2, 't2')
        ld(16'h0055, 16'hf01d);   // ('HLT',)
        ld(16'h0056, 16'hf81c);   // ('WWD', 0, 2, 0)
        ld(16'h0057, 16'h7440);   // ('LWD', 0, 1, 64)
        ld(16'h0058, 16'h7542);   // ('LWD', 1, 1, 66)
        ld(16'h0059, 16'hf01c);   // ('WWD', 0, 0, 0)
        ld(16'h005a, 16'hf41c);   // ('WWD', 0, 1, 0)
        ld(16'h005b, 16'hf01d);   // ('HLT',)
        ld(16'h005c, 16'hf01c);   // ('WWD', 0, 0, 0)
        ld(16'h8000, 16'ha5a5);
        ld(16'h8001, 16'h1111);
        ld(16'h8002, 16'h2222);
        ld(16'h8003, 16'h3333);
        ld(16'h8004, 16'h4444);
        ld(16'h8005, 16'h0123);
        ld(16'h8006, 16'h0050);
        ld(16'h8007, 16'h7777);
    endtask

    // wait until the ref has halted and the DUT has produced at least as much bus/output activity
    task wait_done(input integer cap);
        integer n;
        begin
            n = 0;
            while (!(halted && mdut.ntx >= mref.ntx && mdut.nout >= mref.nout) && n < cap) begin
                @(negedge clk); n = n + 1;
            end
            repeat (30) @(negedge clk);
        end
    endtask

    integer i, lim;
    reg bad;
    initial begin
        reset_n = 1'b1;
        #1 reset_n = 1'b0;
        clear_mem();
        load_prog_A();
        #22 reset_n = 1'b1;                     // t = 23: between clock edges; fetch of address 0 starts at once
        wait (mref.ntx >= 45);
        @(posedge clk); #3 reset_n = 1'b0;      // asynchronous reset in the middle of the program
        @(negedge clk); @(negedge clk); #2 reset_n = 1'b1;
        wait_done(3000);

        // Phase B
        @(posedge clk); #2 reset_n = 1'b0;
        cyc_en = 0;
        clear_mem();
        load_prog_B();
        @(negedge clk); @(negedge clk); #3 reset_n = 1'b1;
        wait_done(6000);

        // transaction-level comparison (both phases)
        lim = (mref.ntx > mdut.ntx) ? mref.ntx : mdut.ntx;
        if (lim > 4096) lim = 4096;
        for (i = 0; i < lim; i = i + 1) begin
            samples = samples + 1;
            bad = 0;
            if (i >= mref.ntx || i >= mdut.ntx) bad = 1;
            else begin
                if (mref.lg_wr[i] !== mdut.lg_wr[i] || mref.lg_addr[i] !== mdut.lg_addr[i] || mref.lg_data[i] !== mdut.lg_data[i]) bad = 1;
                if (!mref.lg_wr[i] && mref.lg_addr[i] < 16'h4000 && mref.lg_ni[i] !== mdut.lg_ni[i]) bad = 1;
            end
            if (bad) begin
                if (e_tx == 0) $display("Hint: first bus transaction mismatch at index %0d: ref rw=%b a=%h d=%h ni=%0d / dut rw=%b a=%h d=%h ni=%0d",
                    i, mref.lg_wr[i], mref.lg_addr[i], mref.lg_data[i], mref.lg_ni[i], mdut.lg_wr[i], mdut.lg_addr[i], mdut.lg_data[i], mdut.lg_ni[i]);
                e_tx = e_tx + 1; errors = errors + 1;
            end
        end
        lim = (mref.nout > mdut.nout) ? mref.nout : mdut.nout;
        if (lim > 4096) lim = 4096;
        for (i = 0; i < lim; i = i + 1) begin
            samples = samples + 1;
            if (i >= mref.nout || i >= mdut.nout || mref.out_log[i] !== mdut.out_log[i]) begin
                if (e_out == 0) $display("Hint: first output_port (WWD) mismatch at index %0d: ref %h dut %h", i, mref.out_log[i], mdut.out_log[i]);
                e_out = e_out + 1; errors = errors + 1;
            end
        end
        $display("Hint: %0d bus transactions (ref) / %0d (dut), %0d WWD outputs (ref) / %0d (dut)", mref.ntx, mdut.ntx, mref.nout, mdut.nout);
        $finish;
    end

    final begin
        if (e_rd) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "readM", e_rd, t_rd);
        else $display("Hint: Output '%s' has no mismatches.", "readM");
        if (e_ad) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "address", e_ad, t_ad);
        else $display("Hint: Output '%s' has no mismatches.", "address");
        if (e_ni) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "num_inst", e_ni, t_ni);
        else $display("Hint: Output '%s' has no mismatches.", "num_inst");
        if (e_op) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "output_port", e_op, t_op);
        else $display("Hint: Output '%s' has no mismatches.", "output_port");
        $display("Hint: %0d bus-transaction mismatches, %0d WWD-output mismatches", e_tx, e_out);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
