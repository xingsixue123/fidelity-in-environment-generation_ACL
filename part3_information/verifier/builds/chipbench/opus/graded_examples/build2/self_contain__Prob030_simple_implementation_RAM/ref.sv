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
    // 8 x 4 dual-port RAM, contents initialised to 0, registered read
    // (old data on a same-address read/write), read_data holds when read_en=0,
    // asynchronous reset clears read_data.
    // Unspecified behaviour is modelled as X (= don't care for the testbench):
    //  - whether a reset also clears the array: entries that are not 0 become X
    //  - writes to addresses 8..255: the aliased entry write_addr[2:0] becomes X
    //  - reads from addresses 8..255: read_data becomes X
    reg [3:0] mem [0:7];
    integer i;
    initial for (i = 0; i < 8; i = i + 1) mem[i] = 4'd0;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            read_data <= 4'd0;
            for (i = 0; i < 8; i = i + 1)
                if (mem[i] !== 4'd0) mem[i] <= 4'bxxxx;
        end else begin
            if (write_en) begin
                if (write_addr < 8'd8) mem[write_addr[2:0]] <= write_data;
                else                   mem[write_addr[2:0]] <= 4'bxxxx;
            end
            if (read_en)
                read_data <= (read_addr < 8'd8) ? mem[read_addr[2:0]] : 4'bxxxx;
        end
    end
endmodule
