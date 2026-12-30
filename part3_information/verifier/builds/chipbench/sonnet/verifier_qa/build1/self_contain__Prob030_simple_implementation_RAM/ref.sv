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
    // 8 x 4 RAM, all locations initialised to 0000; synchronous write, registered (synchronous) read.
    // The asynchronous reset clears read_data only.
    reg [3:0] Ref_mem [0:7];
    integer   Ref_i;
    initial begin
        for (Ref_i = 0; Ref_i < 8; Ref_i = Ref_i + 1) Ref_mem[Ref_i] = 4'd0;
    end

    always @(posedge clk) begin
        if (write_en) Ref_mem[write_addr[2:0]] <= write_data;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)       read_data <= 4'd0;
        else if (read_en) read_data <= Ref_mem[read_addr[2:0]];   // old contents when written in the same cycle
    end
endmodule
