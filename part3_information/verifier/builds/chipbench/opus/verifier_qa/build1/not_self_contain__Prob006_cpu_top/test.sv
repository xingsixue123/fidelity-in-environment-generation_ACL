`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_readM = 0;
    int errortime_readM = 0;
    int errors_address = 0;
    int errortime_address = 0;
    int errors_num_inst = 0;
    int errortime_num_inst = 0;
    int errors_output_port = 0;
    int errortime_output_port = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        reset_n;
    logic        inputReady;
    wire         readM_ref, readM_dut;
    wire  [15:0] address_ref, address_dut;
    wire  [15:0] num_inst_ref, num_inst_dut;
    wire  [15:0] output_port_ref, output_port_dut;
    wire  [15:0] data_ref, data_dut;

    // ---------------------------------------------------------------- memory model
    // One memory answers the reference's fetch requests (the design's only when the design requests
    // and the reference does not).  data is driven while a request is active; inputReady is raised at
    // the falling clock edge after 0..3 wait cycles and cleared at the next rising edge, so the
    // instruction is captured by the rising edge that ends the cycle.
    logic [15:0] mem [0:4095];
    initial begin
        for (int i = 0; i < 4096; i++) mem[i] = 16'h0000;
        mem[0] = 16'h6012;   // LHI 0 0 18
        mem[1] = 16'h5034;   // ORI 0 0 52
        mem[2] = 16'hf01c;   // WWD 0
        mem[3] = 16'h41ff;   // ADI 0 1 255
        mem[4] = 16'hf41c;   // WWD 1
        mem[5] = 16'hf180;   // ADD 0 1 2
        mem[6] = 16'hf81c;   // WWD 2
        mem[7] = 16'hf6c1;   // SUB 1 2 3
        mem[8] = 16'hfc1c;   // WWD 3
        mem[9] = 16'hfcc3;   // ORR 3 0 3
        mem[10] = 16'hfc1c;   // WWD 3
        mem[11] = 16'hfa80;   // ADD 2 2 2
        mem[12] = 16'hfa80;   // ADD 2 2 2
        mem[13] = 16'hfa80;   // ADD 2 2 2
        mem[14] = 16'hf81c;   // WWD 2
        mem[15] = 16'h5541;   // ORI 1 1 65
        mem[16] = 16'hf41c;   // WWD 1
        mem[17] = 16'h62a5;   // LHI 0 2 165
        mem[18] = 16'h4a7f;   // ADI 2 2 127
        mem[19] = 16'hf81c;   // WWD 2
        mem[20] = 16'hfa41;   // SUB 2 2 1
        mem[21] = 16'hf41c;   // WWD 1
        mem[22] = 16'h1002;   // BEQ 0 0 2
        mem[23] = 16'hf01c;   // WWD 0
        mem[24] = 16'h1105;   // BEQ 0 1 5
        mem[25] = 16'hf81c;   // WWD 2
        mem[26] = 16'h901d;   // JMP skip
        mem[27] = 16'hfc1c;   // WWD 3
        mem[28] = 16'hfc1c;   // WWD 3
        mem[29] = 16'h6100;   // LHI 0 1 0
        mem[30] = 16'h6200;   // LHI 0 2 0
        mem[31] = 16'h4a05;   // ADI 2 2 5
        mem[32] = 16'h4501;   // ADI 1 1 1
        mem[33] = 16'hf41c;   // WWD 1
        mem[34] = 16'h1602;   // BEQ 1 2 2
        mem[35] = 16'h9020;   // JMP up
        mem[36] = 16'hffc1;   // SUB 3 3 3
        mem[37] = 16'hfc1c;   // WWD 3
        mem[38] = 16'h4f80;   // ADI 3 3 128
        mem[39] = 16'hfc1c;   // WWD 3
        mem[40] = 16'h6000;   // LHI 0 0 0
        mem[41] = 16'h6100;   // LHI 0 1 0
        mem[42] = 16'h4504;   // ADI 1 1 4
        mem[43] = 16'h45ff;   // ADI 1 1 255
        mem[44] = 16'hf41c;   // WWD 1
        mem[45] = 16'h1402;   // BEQ 1 0 2
        mem[46] = 16'h10fd;   // BEQ 0 0 -3
        mem[47] = 16'hf783;   // ORR 1 3 2
        mem[48] = 16'hf81c;   // WWD 2
        mem[49] = 16'hff00;   // ADD 3 3 0
        mem[50] = 16'hf01c;   // WWD 0
        mem[51] = 16'h6380;   // LHI 0 3 128
        mem[52] = 16'h5f81;   // ORI 3 3 129
        mem[53] = 16'hfc1c;   // WWD 3
        mem[54] = 16'h4fff;   // ADI 3 3 255
        mem[55] = 16'hfc1c;   // WWD 3
        mem[56] = 16'h507f;   // ORI 0 0 127
        mem[57] = 16'hf340;   // ADD 0 3 1
        mem[58] = 16'hf41c;   // WWD 1
        mem[59] = 16'h1f03;   // BEQ 3 3 3
        mem[60] = 16'hfc1c;   // WWD 3
        mem[61] = 16'hfc1c;   // WWD 3
        mem[62] = 16'h9200;   // JMP far
        mem[512] = 16'hf41c;   // WWD 1
        mem[513] = 16'h4410;   // ADI 1 0 16
        mem[514] = 16'hf01c;   // WWD 0
        mem[515] = 16'h9203;   // JMP end
    end

    wire        ref_req  = (readM_ref === 1'b1);
    wire        dut_req  = (readM_dut === 1'b1);
    wire        serve    = ref_req || dut_req;
    wire [15:0] req_addr = ref_req ? address_ref : address_dut;
    wire [15:0] mem_word = mem[req_addr[11:0]];
    assign data_ref = serve ? mem_word : 16'bz;
    assign data_dut = serve ? mem_word : 16'bz;

    int wcnt = 0;
    int wlat = 0;
    always @(negedge clk) begin
        if (serve) begin
            if (wcnt >= wlat) inputReady <= 1'b1;
            wcnt <= wcnt + 1;
        end else begin
            wcnt <= 0;
            case ($urandom % 8)
                0, 1, 2, 3: wlat <= 0;
                4, 5:       wlat <= 1;
                6:          wlat <= 2;
                default:    wlat <= 3;
            endcase
        end
    end
    always @(posedge clk) inputReady <= 1'b0;

    // ---------------------------------------------------------------- the two CPUs
    RefModule good1 (
        .readM(readM_ref), .address(address_ref), .data(data_ref), .inputReady(inputReady),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_ref), .output_port(output_port_ref) );

    TopModule top_module1 (
        .readM(readM_dut), .address(address_dut), .data(data_dut), .inputReady(inputReady),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_dut), .output_port(output_port_dut) );

    wire m_readM    = (readM_ref    === (readM_ref    ^ readM_dut    ^ readM_ref));
    wire m_address  = (address_ref  === (address_ref  ^ address_dut  ^ address_ref));
    wire m_num_inst = (num_inst_ref === (num_inst_ref ^ num_inst_dut ^ num_inst_ref));
    // output_port must be high impedance exactly when the reference's is
    wire m_output_port = (output_port_ref === 16'bz) ? (output_port_dut === 16'bz) :
                         (output_port_ref === (output_port_ref ^ output_port_dut ^ output_port_ref));
    wire tb_match = m_readM && m_address && m_num_inst && m_output_port;

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!m_readM) begin
            if (errors_readM == 0) errortime_readM = $time;
            errors_readM++;
        end
        if (!m_address) begin
            if (errors_address == 0) errortime_address = $time;
            errors_address++;
        end
        if (!m_num_inst) begin
            if (errors_num_inst == 0) errortime_num_inst = $time;
            errors_num_inst++;
        end
        if (!m_output_port) begin
            if (errors_output_port == 0) errortime_output_port = $time;
            errors_output_port++;
        end
    end

    // ---------------------------------------------------------------- stimulus
    initial begin
        reset_n <= 1'b0; inputReady <= 1'b0;
        repeat (3) @(posedge clk);
        #2 reset_n = 1'b1;
        // first run, interrupted by an asynchronous reset in the middle of the program
        wait (num_inst_ref == 16'd33);
        @(posedge clk);
        #2 reset_n = 1'b0;
        repeat (3) @(posedge clk);
        #2 reset_n = 1'b1;
        // second run to the final endless JMP loop
        wait (num_inst_ref > 16'd5 && address_ref == 16'd515);
        repeat (60) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_readM) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "readM", errors_readM, errortime_readM);
        else $display("Hint: Output '%s' has no mismatches.", "readM");
        if (errors_address) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "address", errors_address, errortime_address);
        else $display("Hint: Output '%s' has no mismatches.", "address");
        if (errors_num_inst) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "num_inst", errors_num_inst, errortime_num_inst);
        else $display("Hint: Output '%s' has no mismatches.", "num_inst");
        if (errors_output_port) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "output_port", errors_output_port, errortime_output_port);
        else $display("Hint: Output '%s' has no mismatches.", "output_port");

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
