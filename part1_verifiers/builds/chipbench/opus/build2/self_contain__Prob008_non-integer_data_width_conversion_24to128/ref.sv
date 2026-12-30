`timescale 1 ps/1 ps
// Reference: 24 -> 128 bit conversion (16 inputs = 3 outputs). Every valid input is shifted into
// a 120-bit register; on the 6th/11th/16th valid input (count 5/10/15 mod 16) the output word
// {acc[119:0], in[23:16]} / {acc[111:0], in[23:8]} / {acc[103:0], in[23:0]} is registered with
// valid_out=1 for one cycle; data_out holds otherwise. Asynchronous active-low reset.
module RefModule (
    input  wire          clk,
    input  wire          rst_n,
    input  wire          valid_in,
    input  wire [23:0]   data_in,
    output reg           valid_out,
    output reg  [127:0]  data_out
);
    reg [3:0]   cnt;
    reg [119:0] acc;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 4'd0; acc <= 120'd0; valid_out <= 1'b0; data_out <= 128'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                cnt <= cnt + 4'd1;
                acc <= {acc[95:0], data_in};
                case (cnt)
                    4'd5:  begin valid_out <= 1'b1; data_out <= {acc[119:0], data_in[23:16]}; end
                    4'd10: begin valid_out <= 1'b1; data_out <= {acc[111:0], data_in[23:8]};  end
                    4'd15: begin valid_out <= 1'b1; data_out <= {acc[103:0], data_in[23:0]};  end
                    default: ;
                endcase
            end
        end
    end
endmodule
