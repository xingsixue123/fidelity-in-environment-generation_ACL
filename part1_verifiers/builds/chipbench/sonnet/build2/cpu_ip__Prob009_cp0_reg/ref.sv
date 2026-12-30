// CP0 register file (OpenMIPS style). Sequential part on posedge clk with synchronous reset; data_o is combinational.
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
    localparam [4:0] R_COUNT = 5'd9, R_COMPARE = 5'd11, R_STATUS = 5'd12, R_CAUSE = 5'd13,
                     R_EPC = 5'd14, R_PRID = 5'd15, R_CONFIG = 5'd16;

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'h0;
            compare_o   <= 32'h0;
            status_o    <= 32'h10000000;
            cause_o     <= 32'h0;
            epc_o       <= 32'h0;
            config_o    <= 32'h00008000;
            prid_o      <= 32'h004C0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o        <= count_o + 32'd1;
            cause_o[15:10] <= int_i;
            if (compare_o != 32'h0 && count_o == compare_o)
                timer_int_o <= 1'b1;

            if (we_i) begin
                case (waddr_i)
                    R_COUNT:   count_o <= data_i;
                    R_COMPARE: begin
                        compare_o   <= data_i;
                        timer_int_o <= 1'b0;
                    end
                    R_STATUS:  status_o <= data_i;
                    R_EPC:     epc_o <= data_i;
                    R_CAUSE: begin
                        cause_o[9:8] <= data_i[9:8];
                        cause_o[23]  <= data_i[23];
                        cause_o[22]  <= data_i[22];
                    end
                    default: ;
                endcase
            end

            case (excepttype_i)
                32'h00000001: begin   // interrupt: epc/BD always updated
                    if (is_in_delayslot_i) begin
                        epc_o <= current_inst_addr_i - 32'd4;
                        cause_o[31] <= 1'b1;
                    end else begin
                        epc_o <= current_inst_addr_i;
                        cause_o[31] <= 1'b0;
                    end
                    status_o[1]   <= 1'b1;
                    cause_o[6:2]  <= 5'b00000;
                end
                32'h00000008, 32'h0000000a, 32'h0000000d, 32'h0000000c: begin
                    if (status_o[1] == 1'b0) begin
                        if (is_in_delayslot_i) begin
                            epc_o <= current_inst_addr_i - 32'd4;
                            cause_o[31] <= 1'b1;
                        end else begin
                            epc_o <= current_inst_addr_i;
                            cause_o[31] <= 1'b0;
                        end
                    end
                    status_o[1] <= 1'b1;
                    case (excepttype_i[3:0])
                        4'h8: cause_o[6:2] <= 5'd8;
                        4'ha: cause_o[6:2] <= 5'd10;
                        4'hc: cause_o[6:2] <= 5'd12;
                        default: cause_o[6:2] <= 5'd13;
                    endcase
                end
                32'h0000000e: status_o[1] <= 1'b0;   // ERET
                default: ;
            endcase
        end
    end

    always @(*) begin
        if (rst) data_o = 32'h0;
        else begin
            case (raddr_i)
                R_COUNT:   data_o = count_o;
                R_COMPARE: data_o = compare_o;
                R_STATUS:  data_o = status_o;
                R_CAUSE:   data_o = cause_o;
                R_EPC:     data_o = epc_o;
                R_PRID:    data_o = prid_o;
                R_CONFIG:  data_o = config_o;
                default:   data_o = 32'h0;     // unspecified by the prompt (masked in tb)
            endcase
        end
    end
endmodule
