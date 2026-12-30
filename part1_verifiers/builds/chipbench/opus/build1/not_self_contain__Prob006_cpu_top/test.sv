`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    reg  reset_n;
    wire readM_ref, readM_dut;
    wire [15:0] address_ref, address_dut, num_inst_ref, num_inst_dut, output_port_ref, output_port_dut;
    wire [15:0] data_ref, data_dut;          // the two data buses (CPU <-> its own memory model)
    reg  inputReady_ref = 1'b0, inputReady_dut = 1'b0;

    reg chk_en = 1'b1;
    integer errors = 0, samples = 0;
    integer err_readM = 0, errt_readM = 0, err_address = 0, errt_address = 0, err_num_inst = 0, errt_num_inst = 0;
    integer err_output_port = 0, errt_output_port = 0, err_data = 0, errt_data = 0;

    RefModule good1 (
        .readM(readM_ref), .address(address_ref), .data(data_ref), .inputReady(inputReady_ref),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_ref), .output_port(output_port_ref) );

    TopModule top_module1 (
        .readM(readM_dut), .address(address_dut), .data(data_dut), .inputReady(inputReady_dut),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_dut), .output_port(output_port_dut) );

    // ------------------------------------------------------------------ program memory models
    // One model per CPU, identical contents and identical (deterministic) latency sequence.
    // While readM is 1 the model counts falling edges; after lat(n) of them (n = index of the
    // request) it drives data = prog[address] and inputReady = 1 from a falling edge, so the CPU
    // samples both at the following rising edge. Once readM is 0 at a falling edge the bus is
    // released and inputReady drops.
    reg [15:0] prog [0:65535];
    function automatic integer lat(input integer n);
        lat = (n * 7 + n / 3) % 4;          // 0..3 extra wait cycles
        if (n % 13 == 6) lat = 6;
    endfunction

    reg        drv_ref = 1'b0, drv_dut = 1'b0;
    reg [15:0] dv_ref, dv_dut;
    integer    req_ref = 0, req_dut = 0, wc_ref = 0, wc_dut = 0;
    assign data_ref = drv_ref ? dv_ref : 16'bz;
    assign data_dut = drv_dut ? dv_dut : 16'bz;

    always @(negedge clk) begin
        if (readM_ref === 1'b1) begin
            if (wc_ref >= lat(req_ref)) begin inputReady_ref <= 1'b1; drv_ref <= 1'b1; dv_ref <= prog[address_ref]; end
            else wc_ref = wc_ref + 1;
        end else begin
            if (inputReady_ref) req_ref = req_ref + 1;
            inputReady_ref <= 1'b0; drv_ref <= 1'b0; wc_ref = 0;
        end
    end
    always @(negedge clk) begin
        if (readM_dut === 1'b1) begin
            if (wc_dut >= lat(req_dut)) begin inputReady_dut <= 1'b1; drv_dut <= 1'b1; dv_dut <= prog[address_dut]; end
            else wc_dut = wc_dut + 1;
        end else begin
            if (inputReady_dut) req_dut = req_dut + 1;
            inputReady_dut <= 1'b0; drv_dut <= 1'b0; wc_dut = 0;
        end
    end

    // ------------------------------------------------------------------ comparison
    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (readM_ref !== (readM_ref ^ readM_dut ^ readM_ref)) begin
                if (err_readM == 0) errt_readM = $time; err_readM = err_readM + 1; bad = 1'b1; end
            if (address_ref !== (address_ref ^ address_dut ^ address_ref)) begin
                if (err_address == 0) errt_address = $time; err_address = err_address + 1; bad = 1'b1; end
            if (num_inst_ref !== (num_inst_ref ^ num_inst_dut ^ num_inst_ref)) begin
                if (err_num_inst == 0) errt_num_inst = $time; err_num_inst = err_num_inst + 1; bad = 1'b1; end
            // output_port and the data bus: exact 4-state comparison (z when not driven)
            if (output_port_ref !== output_port_dut) begin
                if (err_output_port == 0) errt_output_port = $time; err_output_port = err_output_port + 1; bad = 1'b1; end
            if (data_ref !== data_dut) begin
                if (err_data == 0) errt_data = $time; err_data = err_data + 1; bad = 1'b1; end
            if (bad) errors = errors + 1;
        end
    endtask
    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    // ------------------------------------------------------------------ stimulus
    task automatic reset_pulse(input integer ncyc);
        @(posedge clk); #3 reset_n = 1'b0;
        repeat (ncyc) @(posedge clk);
        #3 reset_n = 1'b1;                 // released between edges: the fetch of 0 starts at once
    endtask

    initial begin : stimulus
        integer k;
        prog[16'h0000] = 16'h6012;
        prog[16'h0001] = 16'h5034;
        prog[16'h0002] = 16'hf01c;
        prog[16'h0003] = 16'h6180;
        prog[16'h0004] = 16'hf41c;
        prog[16'h0005] = 16'h45ff;
        prog[16'h0006] = 16'hf41c;
        prog[16'h0007] = 16'hf180;
        prog[16'h0008] = 16'hf81c;
        prog[16'h0009] = 16'hf1c1;
        prog[16'h000a] = 16'hfc1c;
        prog[16'h000b] = 16'hf382;
        prog[16'h000c] = 16'hf81c;
        prog[16'h000d] = 16'hf783;
        prog[16'h000e] = 16'hf81c;
        prog[16'h000f] = 16'hf084;
        prog[16'h0010] = 16'hf81c;
        prog[16'h0011] = 16'hf085;
        prog[16'h0012] = 16'hf81c;
        prog[16'h0013] = 16'hfc86;
        prog[16'h0014] = 16'hf81c;
        prog[16'h0015] = 16'hfc87;
        prog[16'h0016] = 16'hf81c;
        prog[16'h0017] = 16'hf087;
        prog[16'h0018] = 16'hf81c;
        prog[16'h0019] = 16'hf000;
        prog[16'h001a] = 16'hf01c;
        prog[16'h001b] = 16'h427f;
        prog[16'h001c] = 16'hf81c;
        prog[16'h001d] = 16'h4a80;
        prog[16'h001e] = 16'hf81c;
        prog[16'h001f] = 16'h4afd;
        prog[16'h0020] = 16'hf81c;
        prog[16'h0021] = 16'h5741;
        prog[16'h0022] = 16'hfc1c;
        prog[16'h0023] = 16'h5313;
        prog[16'h0024] = 16'hfc1c;
        prog[16'h0025] = 16'h63a5;
        prog[16'h0026] = 16'hfc1c;
        prog[16'h0027] = 16'hfc45;
        prog[16'h0028] = 16'hf41c;
        prog[16'h0029] = 16'hf541;
        prog[16'h002a] = 16'hf41c;
        prog[16'h002b] = 16'hf444;
        prog[16'h002c] = 16'hf446;
        prog[16'h002d] = 16'hf41c;
        prog[16'h002e] = 16'h6000;
        prog[16'h002f] = 16'h4005;
        prog[16'h0030] = 16'h4100;
        prog[16'h0031] = 16'h6200;
        prog[16'h0032] = 16'h4a03;
        prog[16'h0033] = 16'h6300;
        prog[16'h0034] = 16'h1102;
        prog[16'h0035] = 16'hf81c;
        prog[16'h0036] = 16'hf01c;
        prog[16'h0037] = 16'h0118;
        prog[16'h0038] = 16'hf41c;
        prog[16'h0039] = 16'h0203;
        prog[16'h003a] = 16'hf01c;
        prog[16'h003b] = 16'hf01c;
        prog[16'h003c] = 16'hf81c;
        prog[16'h003d] = 16'h1212;
        prog[16'h003e] = 16'h2002;
        prog[16'h003f] = 16'hf41c;
        prog[16'h0040] = 16'h300f;
        prog[16'h0041] = 16'h2c0e;
        prog[16'h0042] = 16'h3c0d;
        prog[16'h0043] = 16'hfc1c;
        prog[16'h0044] = 16'h1f01;
        prog[16'h0045] = 16'hf81c;
        prog[16'h0046] = 16'h6000;
        prog[16'h0047] = 16'h4d0a;
        prog[16'h0048] = 16'hf100;
        prog[16'h0049] = 16'hf01c;
        prog[16'h004a] = 16'h45ff;
        prog[16'h004b] = 16'h07fd;
        prog[16'h004c] = 16'hf01c;
        prog[16'h004d] = 16'h9200;
        prog[16'h004e] = 16'hf01c;
        prog[16'h004f] = 16'h63ee;
        prog[16'h0050] = 16'hfc1c;
        prog[16'h0051] = 16'h9401;
        prog[16'h0200] = 16'ha280;
        prog[16'h0201] = 16'h6211;
        prog[16'h0202] = 16'hf81c;
        prog[16'h0203] = 16'hfc1c;
        prog[16'h0204] = 16'hf01c;
        prog[16'h0205] = 16'h6002;
        prog[16'h0206] = 16'h5040;
        prog[16'h0207] = 16'hf05a;
        prog[16'h0208] = 16'hf41c;
        prog[16'h0209] = 16'hf01c;
        prog[16'h020a] = 16'h6300;
        prog[16'h020b] = 16'h6000;
        prog[16'h020c] = 16'h4e04;
        prog[16'h020d] = 16'h4d06;
        prog[16'h020e] = 16'hf200;
        prog[16'h020f] = 16'hf006;
        prog[16'h0210] = 16'h45ff;
        prog[16'h0211] = 16'h07fd;
        prog[16'h0212] = 16'hf01c;
        prog[16'h0213] = 16'h4aff;
        prog[16'h0214] = 16'h28f9;
        prog[16'h0215] = 16'hf81c;
        prog[16'h0216] = 16'h9400;
        prog[16'h0240] = 16'hf41c;
        prog[16'h0241] = 16'hf405;
        prog[16'h0242] = 16'hf01c;
        prog[16'h0243] = 16'hf499;
        prog[16'h0280] = 16'hfc1c;
        prog[16'h0281] = 16'h4001;
        prog[16'h0282] = 16'hfc99;
        prog[16'h0380] = 16'h625a;
        prog[16'h0381] = 16'hf81c;
        prog[16'h0382] = 16'h1b02;
        prog[16'h0383] = 16'h0b6d;
        prog[16'h0384] = 16'hfc1c;
        prog[16'h03f0] = 16'hf01c;
        prog[16'h03f1] = 16'h9401;
        prog[16'h0400] = 16'h1f80;
        prog[16'h0401] = 16'h9401;
        reset_n = 1'b0;
        repeat (3) @(posedge clk);
        #3 reset_n = 1'b1;
        // run the whole program until it spins in the final JMP loop
        k = 0;
        while (address_ref !== 16'h0401 && k < 5000) begin @(posedge clk); k = k + 1; end
        repeat (40) @(posedge clk);
        // reset, run part of the program, reset during a WWD execute cycle, run again
        reset_pulse(2);
        repeat (150) @(posedge clk);
        @(negedge clk); while (output_port_ref === 16'bz) @(negedge clk);
        #1 reset_n = 1'b0;                 // asynchronous: output_port must return to z at once
        repeat (2) @(posedge clk);
        #3 reset_n = 1'b1;
        // reset during a fetch that is waiting for inputReady
        repeat (20) @(posedge clk);
        @(negedge clk); while (!(readM_ref === 1'b1 && inputReady_ref === 1'b0)) @(negedge clk);
        #2 reset_n = 1'b0; #10 reset_n = 1'b1;
        k = 0;
        while (address_ref !== 16'h0401 && k < 5000) begin @(posedge clk); k = k + 1; end
        repeat (20) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (err_readM) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "readM", err_readM, errt_readM);
        else $display("Hint: Output '%s' has no mismatches.", "readM");
        if (err_address) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "address", err_address, errt_address);
        else $display("Hint: Output '%s' has no mismatches.", "address");
        if (err_num_inst) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "num_inst", err_num_inst, errt_num_inst);
        else $display("Hint: Output '%s' has no mismatches.", "num_inst");
        if (err_output_port) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "output_port", err_output_port, errt_output_port);
        else $display("Hint: Output '%s' has no mismatches.", "output_port");
        if (err_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data", err_data, errt_data);
        else $display("Hint: Output '%s' has no mismatches.", "data");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
