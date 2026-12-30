`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst_n,
    input valid_a,
    input data_a,
    output reg ready_a,
    output reg valid_b,
    output reg [5:0] data_b
);
    reg [2:0] count;
    reg [5:0] shift;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b <= 6'd0;
            count <= 3'd0;
            shift <= 6'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                if (count == 3'd5) begin
                    data_b <= {data_a, shift[5:1]};
                    valid_b <= 1'b1;
                    count <= 3'd0;
                    shift <= 6'd0;
                end else begin
                    shift <= {data_a, shift[5:1]};
                    count <= count + 3'd1;
                end
            end
        end
    end
endmodule
