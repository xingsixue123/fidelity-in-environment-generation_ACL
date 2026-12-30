`default_nettype wire
module RefModule (
    input            clk,
    input            rst_n,
    input            read_en,
    input            write_en,
    input      [7:0] read_addr,
    input      [7:0] write_addr,
    input      [3:0] write_data,
    output reg [3:0] read_data
);
    // 8 x 4-bit dual-port RAM, contents initialised to 0000.
    // Registered read: on a rising edge with read_en, read_data <= contents of
    // read_addr as they were before that edge (a same-edge write to the same
    // address is visible only from the next read); read_en low -> hold.
    // rst_n (async, active low) clears read_data.
    // Don't-care modelling (X = any value accepted):
    //  - whether a reset also clears the memory is not specified: on every reset
    //    each non-zero location becomes X (0 if cleared, old value if kept) until
    //    rewritten; at the first reset the memory is all 0 so nothing changes.
    //  - addresses >= 8 are outside the depth-8 RAM: a read returns X, a write
    //    makes the aliased location X (the testbench never enables them).
    reg [3:0] mem [0:7];
    integer i;
    initial for (i = 0; i < 8; i = i + 1) mem[i] = 4'b0000;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            read_data <= 4'b0000;
            for (i = 0; i < 8; i = i + 1)
                if (mem[i] !== 4'b0000) mem[i] <= 4'bxxxx;
        end else begin
            if (write_en)
                mem[write_addr[2:0]] <= (write_addr < 8'd8) ? write_data : 4'bxxxx;
            if (read_en)
                read_data <= (read_addr < 8'd8) ? mem[read_addr[2:0]] : 4'bxxxx;
        end
    end
endmodule
