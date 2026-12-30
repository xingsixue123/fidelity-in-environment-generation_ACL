// Reference model of the CP0 register file (MIPS-style COUNT/COMPARE/STATUS/CAUSE/EPC/PRID/CONFIG).
// All registers update on the rising clock edge; data_o is a combinational read mux (0 while rst is high).
module RefModule (
    input         clk,
    input         rst,
    input         we_i,
    input  [4:0]  waddr_i,
    input  [4:0]  raddr_i,
    input  [31:0] data_i,
    input  [31:0] excepttype_i,
    input  [5:0]  int_i,
    input  [31:0] current_inst_addr_i,
    input         is_in_delayslot_i,
    output reg [31:0] data_o,
    output reg [31:0] count_o,
    output reg [31:0] compare_o,
    output reg [31:0] status_o,
    output reg [31:0] cause_o,
    output reg [31:0] epc_o,
    output reg [31:0] config_o,
    output reg [31:0] prid_o,
    output reg        timer_int_o
);
    wire        exl_clear = (status_o[1] == 1'b0);
    wire [31:0] exc_epc   = is_in_delayslot_i ? (current_inst_addr_i - 32'd4) : current_inst_addr_i;

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'd0;
            compare_o   <= 32'd0;
            status_o    <= 32'h10000000;
            cause_o     <= 32'd0;
            epc_o       <= 32'd0;
            config_o    <= 32'h00008000;
            prid_o      <= 32'h004C0102;
            timer_int_o <= 1'b0;
        end else begin
            // free-running counter, timer interrupt, IP field
            count_o        <= count_o + 32'd1;
            cause_o[15:10] <= int_i;
            if (compare_o != 32'd0 && count_o == compare_o)
                timer_int_o <= 1'b1;

            // register writes
            if (we_i) begin
                case (waddr_i)
                    5'd9:  count_o <= data_i;
                    5'd11: begin compare_o <= data_i; timer_int_o <= 1'b0; end
                    5'd12: status_o <= data_i;
                    5'd13: begin
                        cause_o[9:8]   <= data_i[9:8];
                        cause_o[23:22] <= data_i[23:22];
                    end
                    5'd14: epc_o <= data_i;
                    default: ;
                endcase
            end

            // exceptions (never applied together with a write to STATUS/CAUSE/EPC by the testbench)
            case (excepttype_i)
                32'h00000001, 32'h00000008, 32'h0000000a, 32'h0000000c, 32'h0000000d: begin
                    status_o[1] <= 1'b1;
                    cause_o[6:2] <= (excepttype_i == 32'h00000001) ? 5'd0 : excepttype_i[4:0];
                    if (excepttype_i == 32'h00000001 || exl_clear) begin
                        cause_o[31] <= is_in_delayslot_i;
                        epc_o       <= exc_epc;
                    end
                end
                32'h0000000e: status_o[1] <= 1'b0;
                default: ;
            endcase
        end
    end

    always @* begin
        data_o = 32'd0;
        if (!rst) begin
            case (raddr_i)
                5'd9:  data_o = count_o;
                5'd11: data_o = compare_o;
                5'd12: data_o = status_o;
                5'd13: data_o = cause_o;
                5'd14: data_o = epc_o;
                5'd15: data_o = prid_o;
                5'd16: data_o = config_o;
                default: data_o = 32'd0;
            endcase
        end
    end
endmodule
