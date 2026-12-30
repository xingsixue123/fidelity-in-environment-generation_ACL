module RefModule(
    input  wire        clk,
    input  wire        rst_n,
    input  wire        valid_in,
    input  wire [7:0]  data_in,
    output reg         valid_out,
    output reg  [15:0] data_out
);
    reg [7:0] first_byte;
    reg pending;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0; data_out <= 16'd0; first_byte <= 8'd0; pending <= 1'b0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (!pending) begin
                    first_byte <= data_in;
                    pending <= 1'b1;
                end else begin
                    data_out <= {first_byte, data_in};
                    valid_out <= 1'b1;
                    pending <= 1'b0;
                end
            end
        end
    end
endmodule
