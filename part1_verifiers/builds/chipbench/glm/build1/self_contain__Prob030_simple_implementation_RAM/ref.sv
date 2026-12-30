module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic read_en,
    input  logic write_en,
    input  logic [7:0] read_addr,
    input  logic [7:0] write_addr,
    input  logic [3:0] write_data,
    output logic [3:0] read_data
);
    logic [3:0] mem [0:7];
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) read_data <= 0;
        else begin
            if (write_en) mem[write_addr[2:0]] <= write_data;
            if (read_en) read_data <= mem[read_addr[2:0]];
        end
    end
    initial for (int i = 0; i < 8; i++) mem[i] = 0;
endmodule
